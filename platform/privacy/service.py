"""Combine every store that holds personal data into one export and one deletion."""

from __future__ import annotations

from typing import Any, Protocol


class PersonalDataSource(Protocol):
    def export_personal_data(self, account_id: str) -> dict[str, Any] | None: ...

    def delete_personal_data(self, account_id: str) -> None: ...


class PrivacyService:
    def __init__(self, sources: list[tuple[str, PersonalDataSource]]) -> None:
        self._sources = sources

    def export_account(self, account_id: str) -> dict[str, Any]:
        sections = {}
        for name, source in self._sources:
            sections[name] = source.export_personal_data(account_id)
        return {"account_id": account_id, "sections": sections}

    def delete_account(self, account_id: str) -> None:
        for _name, source in self._sources:
            source.delete_personal_data(account_id)
