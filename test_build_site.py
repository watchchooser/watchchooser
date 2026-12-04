"""Regression test for build_site.py's loader: watches.json at the repo root can be a plain
array (old scrapes) or a {"parts": [...]} manifest (current scraper output, to stay under
Cloudflare Pages' 25 MiB/file limit) -- load_watches() must handle both."""
import json
import build_site as B


def test_load_watches_handles_plain_array(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = [{"brand": "Seiko", "name": "5"}, {"brand": "Citizen", "name": "Eco"}]
    (tmp_path / "watches.json").write_text(json.dumps(data))
    assert B.load_watches() == data


def test_load_watches_handles_parts_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    part_a = [{"brand": "Seiko", "name": "5"}]
    part_b = [{"brand": "Citizen", "name": "Eco"}]
    (tmp_path / "watches-0.json").write_text(json.dumps(part_a))
    (tmp_path / "watches-1.json").write_text(json.dumps(part_b))
    (tmp_path / "watches.json").write_text(json.dumps({"parts": ["watches-0.json", "watches-1.json"]}))
    assert B.load_watches() == part_a + part_b


def test_main_builds_dist_from_parts_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    watches = [{"brand": "Seiko", "name": "5", "images": ["drop-me.jpg"], "variants": [{"name": "Blue", "sku": "drop-me"}]}]
    (tmp_path / "watches-0.json").write_text(json.dumps(watches))
    (tmp_path / "watches.json").write_text(json.dumps({"parts": ["watches-0.json"]}))
    (tmp_path / "index.html").write_text("<html></html>")
    monkeypatch.setattr(B.review, "reason", lambda w: None)   # bare test records would be held for review
    B.main(str(tmp_path / "dist"))
    out = json.loads((tmp_path / "dist" / "watches.json").read_text())
    assert out[0]["brand"] == "Seiko"
    assert "images" not in out[0]
    assert "sku" not in out[0]["variants"][0]
