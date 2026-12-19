"""Append-only acceptance of a document version. The public site does not store the draft text."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from platform.errors import TermsError, ValidationError
from platform.jsonstore import load_json, save_json
from platform.paths import assert_outside_repo, resolved_store


@dataclass(frozen=True)
class Acceptance:
    id: str
    account_id: str
    document_id: str
    version: str
    body_sha256: str
    accepted_at: str


class TermsLog:
    def __init__(self, root: Path) -> None:
        self._path = resolved_store(root) / "terms.json"

    def publish(self, *, document_id: str, version: str, body: str, effective_on: str) -> str:
        _reject_arbitration(body)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        store = self._load()
        key = f"{document_id}@{version}"
        if key in store["documents"]:
            raise TermsError("that document version is already published")
        store["documents"][key] = {
            "document_id": document_id,
            "version": version,
            "body_sha256": digest,
            "effective_on": effective_on,
        }
        current = store["current"]
        current[document_id] = version
        self._save(store)
        return digest

    def accept(
        self,
        *,
        account_id: str,
        document_id: str,
        version: str,
        body: str,
        accepted_at: datetime,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> Acceptance:
        if accepted_at.tzinfo is None:
            raise ValidationError("timestamp must include a timezone")
        _reject_arbitration(body)
        store = self._load()
        published = store["documents"].get(f"{document_id}@{version}")
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if published is None or published["body_sha256"] != digest:
            raise TermsError("that document version is not current")
        if store["current"].get(document_id) != version:
            raise TermsError("that document version is not current")
        row = {
            "id": str(uuid4()),
            "account_id": account_id,
            "document_id": document_id,
            "version": version,
            "body_sha256": digest,
            "accepted_at": accepted_at.isoformat(),
        }
        store["acceptances"].append(row)
        self._save(store)
        return Acceptance(
            id=row["id"],
            account_id=account_id,
            document_id=document_id,
            version=version,
            body_sha256=digest,
            accepted_at=row["accepted_at"],
        )

    def has_accepted_current(self, account_id: str, document_id: str) -> bool:
        store = self._load()
        version = store["current"].get(document_id)
        if version is None:
            return False
        return any(
            row["account_id"] == account_id
            and row["document_id"] == document_id
            and row["version"] == version
            for row in store["acceptances"]
        )

    def export_personal_data(self, account_id: str) -> dict[str, Any] | None:
        rows = [
            {
                "document_id": row["document_id"],
                "version": row["version"],
                "body_sha256": row["body_sha256"],
                "accepted_at": row["accepted_at"],
            }
            for row in self._load()["acceptances"]
            if row["account_id"] == account_id
        ]
        if not rows:
            return None
        return {"acceptances": rows}

    def delete_personal_data(self, account_id: str) -> None:
        store = self._load()
        kept = []
        for row in store["acceptances"]:
            if row["account_id"] != account_id:
                kept.append(row)
                continue
            store["receipts"].append(
                {
                    "id": str(uuid4()),
                    "document_id": row["document_id"],
                    "version": row["version"],
                    "body_sha256": row["body_sha256"],
                    "accepted_at": row["accepted_at"],
                }
            )
        store["acceptances"] = kept
        self._save(store)

    def receipts(self) -> list[dict[str, str]]:
        return list(self._load()["receipts"])

    def _load(self) -> dict[str, Any]:
        assert_outside_repo(self._path)
        loaded = load_json(
            self._path,
            {"version": 1, "documents": {}, "current": {}, "acceptances": [], "receipts": []},
        )
        loaded.setdefault("documents", {})
        loaded.setdefault("current", {})
        loaded.setdefault("acceptances", [])
        loaded.setdefault("receipts", [])
        return loaded

    def _save(self, store: dict[str, Any]) -> None:
        assert_outside_repo(self._path)
        save_json(self._path, store)


def _reject_arbitration(body: str) -> None:
    if "arbitration" in body.casefold():
        raise TermsError("dispute terms must use the courts")
