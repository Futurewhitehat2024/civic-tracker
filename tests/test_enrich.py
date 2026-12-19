import json
from pathlib import Path

from scrapers.enrich import enrich_published_feeds, write_package_exports
from scrapers.store import save_json
from tests.support import make_context


def test_enrich_adds_tags_and_jurisdiction(tmp_path: Path) -> None:
    federal = tmp_path / "federal.json"
    save_json(
        federal,
        {
            "updated": "2026-11-16T12:00:00-05:00",
            "items": [
                {
                    "id": "fr-2026-10001",
                    "kind": "federal_register",
                    "title": "Section 232 tariffs on steel",
                    "date": "2026-11-12",
                    "url": "https://www.federalregister.gov/documents/2026/11/12/2026-10001/example",
                    "source": "Federal Register",
                    "summary": None,
                    "identifier": "2026-10001",
                    "chamber": None,
                    "documentType": "Rule",
                    "commentsCloseOn": None,
                    "effectiveOn": "2026-12-01",
                    "agencies": ["Office of the United States Trade Representative"],
                },
                {
                    "id": "hr-1-119",
                    "kind": "bill",
                    "title": "Example Act",
                    "date": "2026-11-12",
                    "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
                    "source": "Congress.gov",
                    "summary": None,
                    "identifier": "H.R. 1",
                    "chamber": "house",
                },
            ],
        },
    )
    ctx = make_context(tmp_path, client=None, federal_path=federal, data_dir=tmp_path)
    enrich_published_feeds(ctx)
    payload = json.loads(federal.read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in payload["items"]}
    assert "section-232" in by_id["fr-2026-10001"]["tags"]
    assert "tariff" in by_id["fr-2026-10001"]["tags"]
    assert "ustr" in by_id["fr-2026-10001"]["tags"]
    assert by_id["fr-2026-10001"]["jurisdiction"]["level"] == "federal"
    assert by_id["hr-1-119"]["jurisdiction"]["level"] == "federal"
    assert by_id["hr-1-119"]["tags"] == []
    assert by_id["fr-2026-10001"]["effectiveOn"] == "2026-12-01"


def test_package_exports_skip_missing_feeds(tmp_path: Path) -> None:
    federal = tmp_path / "federal.json"
    save_json(
        federal,
        {
            "updated": "2026-11-16T12:00:00-05:00",
            "items": [
                {
                    "id": "hr-1-119",
                    "kind": "bill",
                    "title": "Example Act",
                    "date": "2026-11-12",
                    "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
                    "source": "Congress.gov",
                    "summary": None,
                    "identifier": "H.R. 1",
                    "chamber": "house",
                    "documentType": None,
                    "tags": [],
                    "jurisdiction": {"level": "federal", "state": None, "countyFips": None},
                }
            ],
        },
    )
    ctx = make_context(tmp_path, client=None, federal_path=federal, data_dir=tmp_path)
    write_package_exports(ctx)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schemaVersion"] == "1.1.0"
    assert (tmp_path / "v1" / "federal.csv").exists()
    assert (tmp_path / "coverage.json").exists() is False
