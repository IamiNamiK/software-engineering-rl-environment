"""Notification data structures."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Notification:
    """A message destined for a single recipient over a single channel."""

    event_id: str
    channel: str
    recipient: str
    subject: str
    body: str


@dataclass(frozen=True, slots=True)
class DeliveryReport:
    """The outcome of delivering one notification."""

    event_id: str
    channel: str
    delivered: bool
    attempts: int
    errors: tuple[str, ...] = ()
