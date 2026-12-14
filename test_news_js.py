"""Runs the JavaScript tests of the watch news feature (tests_js/*.test.mjs) under pytest, so the Tests workflow and the
Deploy gate cover them too. They use node:sqlite with the real schema.sql as a stand-in for Cloudflare D1."""
import pathlib, shutil, subprocess
import pytest


def test_news_js():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    v = subprocess.run([node, "-p", "process.versions.node"], capture_output=True, text=True).stdout.strip()
    if tuple(int(x) for x in v.split(".")[:2]) < (22, 12):
        pytest.skip(f"node {v} is older than 22.12 (the tests need node:sqlite)")
    files = sorted(str(p) for p in pathlib.Path(__file__).with_name("tests_js").glob("*.test.mjs"))
    r = subprocess.run([node, "--test", *files], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
