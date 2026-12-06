"""Reference solution: retrying dispatcher with an explicit channel registry."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable

from notify.errors import ChannelRegistrationError, UnknownChannelError
from notify.models import DeliveryReport, Notification


class Dispatcher:
    """Routes notifications to registered channels with a bounded retry policy."""

    def __init__(
        self,
        *channels: object,
        max_attempts: int = 3,
        retry_delay_seconds: float = 0.0,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int):
            raise ValueError("max_attempts must be an integer")
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        if isinstance(retry_delay_seconds, bool) or not isinstance(
            retry_delay_seconds, (int, float)
        ):
            raise ValueError("retry_delay_seconds must be numeric")
        if retry_delay_seconds < 0:
            raise ValueError("retry_delay_seconds must be non-negative")
        if sleep is not None and not callable(sleep):
            raise ValueError("sleep must be callable")

        self.max_attempts = max_attempts
        self.retry_delay_seconds = float(retry_delay_seconds)
        self._sleep: Callable[[float], None] = sleep or time.sleep
        self._channels: dict[str, object] = {}
        for channel in channels:
            self.register(channel)

    def register(self, channel: object) -> None:
        """Register a channel, rejecting invalid or duplicate names."""
        name = getattr(channel, "name", None)
        if not isinstance(name, str) or not name.strip():
            raise ChannelRegistrationError(
                "channel must expose a non-empty string attribute 'name'"
            )
        if not callable(getattr(channel, "send", None)):
            raise ChannelRegistrationError(
                f"channel {name!r} does not implement send()"
            )
        if name in self._channels:
            raise ChannelRegistrationError(f"channel {name!r} is already registered")
        self._channels[name] = channel

    def available_channels(self) -> list[str]:
        return sorted(self._channels)

    def dispatch(self, notification: Notification) -> DeliveryReport:
        channel = self._channels.get(notification.channel)
        if channel is None:
            raise UnknownChannelError(
                f"unknown channel: {notification.channel!r}"
            )

        errors: list[str] = []
        for attempt in range(1, self.max_attempts + 1):
            try:
                channel.send(notification)  # type: ignore[attr-defined]
            except Exception as exc:  # noqa: BLE001 - transport boundary
                errors.append(f"{type(exc).__name__}: {exc}")
                if attempt < self.max_attempts and self.retry_delay_seconds > 0:
                    self._sleep(self.retry_delay_seconds)
                continue
            return DeliveryReport(
                event_id=notification.event_id,
                channel=notification.channel,
                delivered=True,
                attempts=attempt,
                errors=tuple(errors),
            )

        return DeliveryReport(
            event_id=notification.event_id,
            channel=notification.channel,
            delivered=False,
            attempts=self.max_attempts,
            errors=tuple(errors),
        )

    def dispatch_all(self, notifications: Iterable[Notification]) -> list[DeliveryReport]:
        return [self.dispatch(notification) for notification in notifications]
