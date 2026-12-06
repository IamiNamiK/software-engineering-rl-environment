"""Delivery channels.

Channels are deliberately transport-agnostic: the caller injects a callable that
performs the actual network IO. This keeps the package testable and dependency free.
"""

from __future__ import annotations

from typing import Callable, Protocol, runtime_checkable

from notify.models import Notification

Transport = Callable[[Notification], None]


@runtime_checkable
class Channel(Protocol):
    """Structural contract every delivery channel must satisfy."""

    name: str

    def send(self, notification: Notification) -> None:
        """Deliver the notification or raise an exception."""


class _TransportChannel:
    name = "channel"

    def __init__(self, transport: Transport) -> None:
        if not callable(transport):
            raise ValueError("transport must be callable")
        self._transport = transport

    def send(self, notification: Notification) -> None:
        self._transport(notification)


class EmailChannel(_TransportChannel):
    """Email delivery through an injected mail transport."""

    name = "email"


class SmsChannel(_TransportChannel):
    """SMS delivery through an injected messaging transport."""

    name = "sms"


class WebhookChannel(_TransportChannel):
    """HTTP webhook delivery through an injected client."""

    name = "webhook"
