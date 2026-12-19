"""CSV and JSON exports of rows the account is allowed to see."""

from __future__ import annotations

import csv
import io
import json
from datetime import date

from platform.api.archive import LocalArchive
from platform.entitlements.catalog import DISCLAIMER
from platform.entitlements.local import LocalEntitlements
from platform.errors import EntitlementError, ExportForbidden


def export_dataset(
    archive: LocalArchive,
    entitlements: LocalEntitlements,
    account_id: str,
    dataset: str,
    *,
    today: date,
    fmt: str,
) -> str:
    if dataset in {"fec_donors", "fec_individuals"}:
        raise ExportForbidden("individual donor records are not exported")
    cap = entitlements.export_rows(account_id, dataset)
    if cap < 1:
        raise EntitlementError("export limit reached")
    rows = archive.records_for(account_id, dataset, today=today)[:cap]
    payload = [
        {
            "id": row.id,
            "title": row.title,
            "record_date": row.record_date.isoformat(),
            "source": row.source,
            "source_url": row.source_url,
            "as_of": row.as_of,
            "kind": row.kind,
            "subject_kind": row.subject_kind,
            "ai_written": row.ai_written,
            "disclaimer": row.disclaimer,
        }
        for row in rows
    ]
    if fmt == "json":
        return json.dumps({"items": payload}, indent=2) + "\n"
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(payload[0].keys()) if payload else ["id"])
        writer.writeheader()
        writer.writerows(payload)
        text = buffer.getvalue()
        if dataset in {"investing", "legal"}:
            text = f"# {DISCLAIMER}\n" + text
        return text
    raise ExportForbidden("export format is csv or json")
