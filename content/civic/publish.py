"""Copy validated civic records into the static site."""

import json
from pathlib import Path

from content.civic.validate import CivicRecordError, validate_bill


def build_bill_feed(directory: Path) -> dict:
    paths = sorted(path for path in directory.glob("*.json") if path.is_file())
    if not paths:
        raise CivicRecordError(f"no bill files in {directory}")
    items = []
    for path in paths:
        item = validate_bill(json.loads(path.read_text(encoding="utf-8")))
        if path.stem != item["id"]:
            raise CivicRecordError(f"{path.name} must be named {item['id']}.json")
        items.append(item)
    items.sort(key=lambda item: item["id"])
    retrieved = [source["retrieved"] for item in items for source in item["sources"]]
    return {"updated": max(retrieved), "items": items}


def write_bill_feed(directory: Path, destination: Path) -> dict:
    feed = build_bill_feed(directory)
    destination.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(feed, indent=2, ensure_ascii=False) + "\n"
    destination.write_text(text, encoding="utf-8")
    return feed


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    write_bill_feed(
        root / "content" / "civic" / "bills",
        root / "docs" / "bills" / "bills.json",
    )


if __name__ == "__main__":
    main()
