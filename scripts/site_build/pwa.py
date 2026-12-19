"""Write the web app manifest and icons from the one site-name config."""

import json
from pathlib import Path

from scripts.site_build.policy import brand_name_from_config
from scripts.site_build.records import _solid_png

_GREEN = (29, 74, 60, 255)


def build_manifest(name: str) -> dict:
    short = name if len(name) <= 12 else name.split()[0][:12]
    return {
        "name": name,
        "short_name": short or name,
        "start_url": "./index.html",
        "scope": "./",
        "display": "standalone",
        "background_color": "#f4f3ef",
        "theme_color": "#1d4a3c",
        "icons": [
            {
                "src": "icons/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "icons/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable",
            },
        ],
    }


def build_pwa_from_repo(root: Path) -> str:
    config = (root / "docs" / "js" / "config.js").read_text(encoding="utf-8")
    name = brand_name_from_config(config)
    docs = root / "docs"
    icons = docs / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    (icons / "icon-192.png").write_bytes(_solid_png(192, 192, _GREEN))
    (icons / "icon-512.png").write_bytes(_solid_png(512, 512, _GREEN))
    manifest = build_manifest(name)
    (docs / "manifest.webmanifest").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return name
