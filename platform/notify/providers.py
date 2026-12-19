"""Provider interfaces and console stand-ins. None of these open a network connection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SendResult:
    channel: str
    status: str
    detail: str


@dataclass(frozen=True, slots=True)
class EmailMessage:
    to: str
    subject: str
    body: str
    headers: tuple[tuple[str, str], ...]
    postal_address: str


@dataclass(frozen=True, slots=True)
class SmsMessage:
    to: str
    body: str


@dataclass(frozen=True, slots=True)
class PushMessage:
    subscription_id: str
    title: str
    body: str
    url: str


class EmailProvider(Protocol):
    def send(self, message: EmailMessage) -> SendResult: ...


class SmsProvider(Protocol):
    def send(self, message: SmsMessage) -> SendResult: ...


class PushProvider(Protocol):
    def send(self, message: PushMessage) -> SendResult: ...


@dataclass
class ConsoleEmailProvider:
    outbox: list[EmailMessage] = field(default_factory=list)

    def send(self, message: EmailMessage) -> SendResult:
        self.outbox.append(message)
        return SendResult("email", "sent", "console")


@dataclass
class ConsoleSmsProvider:
    outbox: list[SmsMessage] = field(default_factory=list)

    def send(self, message: SmsMessage) -> SendResult:
        self.outbox.append(message)
        return SendResult("sms", "sent", "console")


@dataclass
class ConsolePushProvider:
    outbox: list[PushMessage] = field(default_factory=list)

    def send(self, message: PushMessage) -> SendResult:
        self.outbox.append(message)
        return SendResult("push", "sent", "console")
