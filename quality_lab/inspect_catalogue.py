"""Small, read-only samples from an existing WatchChooser catalogue on GitHub Actions."""
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
import scraper

HOSTED = {
    "GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
    "GITHUB_REPOSITORY": "watchchooser/watchchooser", "GITHUB_REF": "refs/heads/quality-lab",
    "GITHUB_EVENT_NAME": "push",
}
FIELDS = ("size", "thick", "l2l", "lug", "wr", "mov", "mat")
MAX_BYTES = 5_000_000


def require_hosted():
    if any(os.environ.get(k) != v for k, v in HOSTED.items()):
        raise RuntimeError("Network disabled. Run on the quality-lab GitHub-hosted runner only.")


def catalogue():
    raw = json.loads(Path("watches.json").read_text(encoding="utf-8"))
    if isinstance(raw, list):
        yield from raw
        return
    for part in raw["parts"]:
        if not re.fullmatch(r"watches-\d+\.json", part):
            raise ValueError("Unexpected catalogue filename")
        yield from json.loads(Path(part).read_text(encoding="utf-8"))


def select(config, rows):
    mode, brand, limit, urls = (config[k] for k in ("mode", "brand", "limit", "urls"))
    if mode not in ("offline", "scrape", "lookup") or not isinstance(brand, str) or not brand.strip():
        raise ValueError("Use offline, scrape or lookup and one exact brand name.")
    if type(limit) is not int or not 1 <= limit <= 10 or not isinstance(urls, list):
        raise ValueError("Use a limit of 1 to 10 and a list of URLs.")
    if mode == "lookup":
        if not 1 <= len(urls) <= limit or any(not isinstance(u, str) for u in urls):
            raise ValueError("Lookup requires 1 to limit catalogue URLs.")
    elif urls:
        raise ValueError("URLs are only used in lookup mode.")
    matches = {w["url"]: w for w in rows if w.get("brand") == brand and w.get("url")}
    if not matches or any(u not in matches for u in urls):
        raise ValueError("No matching brand or URL in this branch's catalogue.")
    return [matches[u] for u in dict.fromkeys(urls or list(matches)[:limit])]


def origin(url):
    p = urlsplit(url)
    if (p.scheme != "https" or not p.hostname or p.netloc.lower() != p.hostname
            or not re.fullmatch(r"[a-z0-9.-]+", p.hostname) or "." not in p.hostname):
        raise ValueError("Only standard HTTPS catalogue links are supported")
    return "https://" + p.hostname


def download(url):
    require_hosted()
    origin(url)
    addrs = socket.getaddrinfo(urlsplit(url).hostname, 443, type=socket.SOCK_STREAM)
    if not addrs or any(not ipaddress.ip_address(a[4][0]).is_global for a in addrs):
        raise ValueError("Nonpublic destination")
    with requests.get(url, headers=scraper.UA, allow_redirects=False, timeout=(6, 18),
                      stream=True) as r:
        if r.status_code != 200:
            return r.status_code, ""
        buf = bytearray()
        for chunk in r.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > MAX_BYTES:
                raise ValueError("Response too large")
        return 200, buf.decode("utf-8", errors="replace")


class Reader:
    def __init__(self):
        self.rules = {}
        self.blocked = set()

    def read(self, url):
        require_hosted()
        host = origin(url)
        if host in self.blocked:
            return "host paused", ""
        if host not in self.rules:
            code, body = download(host + "/robots.txt")
            if code not in (200, 404, 410):
                self.blocked.add(host)
                return f"robots HTTP {code}", ""
            rules = RobotFileParser()
            rules.parse(body.splitlines())
            self.rules[host] = rules
        rules = self.rules[host]
        agent = scraper.UA["User-Agent"]
        if not rules.can_fetch(agent, url):
            return "robots disallowed", ""
        rate = rules.request_rate(agent)
        time.sleep(max(2, rules.crawl_delay(agent) or 0,
                       rate.seconds / rate.requests if rate and rate.requests else 0))
        code, body = download(url)
        if code in (403, 429) or code >= 500:
            self.blocked.add(host)
        return ("ok" if code == 200 else f"HTTP {code}"), body


def compare(config, rows):
    selected = select(config, rows)
    reader = Reader()
    results = []
    if config["mode"] != "offline":
        require_hosted()
    for w in selected:
        url = w["url"]
        stored = {k: w.get(k) for k in FIELDS}
        result = {"brand": w["brand"], "url": url, "stored": stored, "status": "offline"}
        results.append(result)
        if config["mode"] == "offline":
            continue
        try:
            status, page = reader.read(url)
            result["status"] = status
            if status != "ok":
                continue
            block = scraper.spec_text(page)
            parsed = scraper.parse_specs(block, w.get("name") or "")
            result["parsed"] = {k: parsed.get(k) for k in FIELDS}
            result["differences"] = [k for k in FIELDS if parsed.get(k) != stored[k]]
            result["dimension_clues"] = [line.strip()[:140] for line in block.splitlines()
                if re.search(r"diameter|width|case size|\d\s*mm\b", line, re.I)][:12]
            if not any(v is not None for v in result["parsed"].values()):
                result["status"] = "no specs found"
        except (requests.RequestException, OSError, ValueError) as exc:
            result["status"] = type(exc).__name__
            try:
                reader.blocked.add(origin(url))
            except ValueError:
                pass
    return results


def main():
    require_hosted()
    config = json.loads(Path("quality-request.json").read_text(encoding="utf-8-sig"))
    results = compare(config, catalogue())
    report = {"commit": os.environ["GITHUB_SHA"], "run": os.environ["GITHUB_RUN_ID"],
              "runner": os.environ["RUNNER_ENVIRONMENT"], "request": config, "results": results}
    Path("quality-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ok = sum(r["status"] == "ok" for r in results)
    changes = sum(bool(r.get("differences")) for r in results)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        print(f"### Quality lab ({config['mode']})\nSelected {len(results)}. Parsed {ok}. "
              f"Rows with differences {changes}. Check the report below for skips and errors. "
              "Differences require review. No catalogue updates.", file=f)
        # Markdown indentation keeps all manufacturer text in a code block.
        print("\n#### Report (JSON)\n", file=f)
        for line in json.dumps(report, indent=2).splitlines():
            print("    " + line, file=f)


if __name__ == "__main__":
    main()
