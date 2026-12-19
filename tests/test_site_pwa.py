"""Offline shell: manifest, service worker, and last-viewed list."""

from pathlib import Path

from scripts.site_build.policy import brand_name_from_config
from scripts.site_build.pwa import build_manifest

ROOT = Path(__file__).resolve().parents[1]
BANNED = ("coming soon", "beta soon", "launching", "sign up", "subscribe")


def test_manifest_name_comes_from_the_site_config() -> None:
    config = (ROOT / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    manifest = build_manifest(brand_name_from_config(config))
    assert manifest["name"] == brand_name_from_config(config)
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "./"
    sizes = {icon["sizes"] for icon in manifest["icons"]}
    assert "192x192" in sizes
    assert "512x512" in sizes
    source = (ROOT / "scripts" / "site_build" / "pwa.py").read_text(encoding="utf-8")
    assert "GovWatcher" not in source
    assert "Civic Tracker" not in source


def test_offline_shell_has_no_teaser_copy() -> None:
    sw = (ROOT / "docs" / "sw.js").read_text(encoding="utf-8")
    offline = (ROOT / "docs" / "offline.html").read_text(encoding="utf-8").lower()
    assert "addEventListener(\"fetch\"" in sw or "addEventListener('fetch'" in sw
    assert "offline.html" in sw
    assert "last-viewed" in sw
    assert "js/offline.js" in sw
    assert "offline.html" in sw
    assert "records-shell-v2" in sw
    offline_js = (ROOT / "docs" / "js" / "offline.js").read_text(encoding="utf-8")
    assert "records-shell-v2" in offline_js
    assert "last-viewed" in offline
    for phrase in BANNED:
        assert phrase not in offline
    assert "chrome web store" not in offline
