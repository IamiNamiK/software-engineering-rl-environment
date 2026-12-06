"""Notification dispatch."""

from __future__ import annotations

from notify.errors import UnknownChannelError
from notify.models import DeliveryReport, Notification


class Dispatcher:
    """Routes notifications to the channels supplied at construction time."""

    def __init__(self, *channels: object, max_attempts: int = 3) -> None:
        self._channels = {
            channel.name: channel  # type: ignore[attr-defined]
            for channel in channels
        }
        self.max_attempts = max_attempts

    def dispatch(self, notification: Notification) -> DeliveryReport:
        channel = self._channels.get(notification.channel)
        if channel is None:
            raise UnknownChannelError(
                f"unknown channel: {notification.channel!r}"
            )

        try:
            channel.send(notification)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001 - transport boundary
            return DeliveryReport(
                event_id=notification.event_id,
                channel=notification.channel,
                delivered=False,
                attempts=1,
                errors=(f"{type(exc).__name__}: {exc}",),
            )

        return DeliveryReport(
            event_id=notification.event_id,
            channel=notification.channel,
            delivered=True,
            attempts=1,
        )
