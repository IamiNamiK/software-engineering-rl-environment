"""Hidden grading suite for the notification dispatcher refactor."""

from __future__ import annotations

import pytest

from notify import (
    ChannelRegistrationError,
    DeliveryReport,
    Dispatcher,
    Notification,
    UnknownChannelError,
)


class RecordingChannel:
    name = "email"

    def __init__(self, name: str = "email") -> None:
        self.name = name
        self.calls = 0
        self.received: list[Notification] = []

    def send(self, notification: Notification) -> None:
        self.calls += 1
        self.received.append(notification)


class FlakyChannel(RecordingChannel):
    def __init__(self, name: str = "email", failures: int = 1) -> None:
        super().__init__(name)
        self.failures = failures

    def send(self, notification: Notification) -> None:
        self.calls += 1
        self.received.append(notification)
        if self.calls <= self.failures:
            raise RuntimeError(f"boom-{self.calls}")


class RecordingSleep:
    def __init__(self) -> None:
        self.calls: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def notification(channel: str = "email", event_id: str = "evt-1") -> Notification:
    return Notification(
        event_id=event_id,
        channel=channel,
        recipient="ops@example.com",
        subject="Deploy finished",
        body="Release is live.",
    )


def test_dispatch_routes_to_the_registered_channel() -> None:
    channel = RecordingChannel()
    report = Dispatcher(channel).dispatch(notification())

    assert channel.calls == 1
    assert report == DeliveryReport(
        event_id="evt-1", channel="email", delivered=True, attempts=1, errors=()
    )
    assert channel.received[0] is not None


def test_channel_receives_the_original_notification_object() -> None:
    channel = RecordingChannel()
    message = notification()
    Dispatcher(channel).dispatch(message)
    assert channel.received[0] is message


def test_unknown_channel_raises() -> None:
    with pytest.raises(UnknownChannelError):
        Dispatcher(RecordingChannel()).dispatch(notification(channel="pager"))


def test_register_adds_a_channel_at_runtime() -> None:
    dispatcher = Dispatcher()
    channel = RecordingChannel("webhook")
    dispatcher.register(channel)
    assert dispatcher.available_channels() == ["webhook"]
    assert dispatcher.dispatch(notification("webhook")).delivered is True
    assert channel.calls == 1


def test_available_channels_are_sorted() -> None:
    dispatcher = Dispatcher(
        RecordingChannel("sms"),
        RecordingChannel("email"),
        RecordingChannel("webhook"),
    )
    assert dispatcher.available_channels() == ["email", "sms", "webhook"]


def test_duplicate_registration_is_rejected_and_first_stays_active() -> None:
    first = RecordingChannel("email")
    second = RecordingChannel("email")
    dispatcher = Dispatcher(first)
    with pytest.raises(ChannelRegistrationError):
        dispatcher.register(second)

    dispatcher.dispatch(notification())
    assert first.calls == 1
    assert second.calls == 0


def test_duplicate_names_in_constructor_are_rejected() -> None:
    with pytest.raises(ChannelRegistrationError):
        Dispatcher(RecordingChannel("email"), RecordingChannel("email"))


@pytest.mark.parametrize(
    "candidate",
    [object(), type("NoSend", (), {"name": "x"})(), type("NoName", (), {"send": lambda s, n: None})()],
)
def test_invalid_channels_are_rejected(candidate: object) -> None:
    with pytest.raises(ChannelRegistrationError):
        Dispatcher().register(candidate)


def test_blank_channel_name_is_rejected() -> None:
    with pytest.raises(ChannelRegistrationError):
        Dispatcher().register(RecordingChannel("   "))


def test_retries_until_success_and_records_failures() -> None:
    channel = FlakyChannel(failures=2)
    report = Dispatcher(channel, max_attempts=3).dispatch(notification())

    assert report.delivered is True
    assert report.attempts == 3
    assert report.errors == ("RuntimeError: boom-1", "RuntimeError: boom-2")
    assert channel.calls == 3


def test_reports_exhaustion_after_all_attempts() -> None:
    channel = FlakyChannel(failures=10)
    report = Dispatcher(channel, max_attempts=2).dispatch(notification())

    assert report == DeliveryReport(
        event_id="evt-1",
        channel="email",
        delivered=False,
        attempts=2,
        errors=("RuntimeError: boom-1", "RuntimeError: boom-2"),
    )
    assert channel.calls == 2


def test_retry_delay_is_applied_between_failures() -> None:
    sleep = RecordingSleep()
    channel = FlakyChannel(failures=2)
    report = Dispatcher(
        channel,
        max_attempts=3,
        retry_delay_seconds=0.25,
        sleep=sleep,
    ).dispatch(notification())

    assert report.delivered is True
    assert sleep.calls == [0.25, 0.25]


def test_zero_delay_does_not_sleep() -> None:
    sleep = RecordingSleep()
    channel = FlakyChannel(failures=3)
    report = Dispatcher(channel, max_attempts=2, sleep=sleep).dispatch(notification())

    assert report.delivered is False
    assert sleep.calls == []


@pytest.mark.parametrize("max_attempts", [0, -1, True, 2.5, "3"])
def test_invalid_max_attempts_is_rejected(max_attempts: object) -> None:
    with pytest.raises(ValueError):
        Dispatcher(RecordingChannel(), max_attempts=max_attempts)  # type: ignore[arg-type]


@pytest.mark.parametrize("delay", [-0.1, "1", True])
def test_invalid_retry_delay_is_rejected(delay: object) -> None:
    with pytest.raises(ValueError):
        Dispatcher(RecordingChannel(), retry_delay_seconds=delay)  # type: ignore[arg-type]


def test_non_callable_sleep_is_rejected() -> None:
    with pytest.raises(ValueError):
        Dispatcher(RecordingChannel(), sleep="not-callable")  # type: ignore[arg-type]


def test_dispatch_all_preserves_order_and_outcomes() -> None:
    email = RecordingChannel("email")
    pager = FlakyChannel("pager", failures=5)
    dispatcher = Dispatcher(email, pager, max_attempts=2)

    reports = dispatcher.dispatch_all(
        [notification("email", "evt-1"), notification("pager", "evt-2"), notification("email", "evt-3")]
    )

    assert [report.event_id for report in reports] == ["evt-1", "evt-2", "evt-3"]
    assert [report.delivered for report in reports] == [True, False, True]
    assert reports[1].attempts == 2


def test_dispatch_all_stops_on_unknown_channel() -> None:
    email = RecordingChannel("email")
    dispatcher = Dispatcher(email)
    with pytest.raises(UnknownChannelError):
        dispatcher.dispatch_all([notification("email"), notification("pager")])
    assert email.calls == 1


def test_dispatch_all_with_no_notifications() -> None:
    assert Dispatcher(RecordingChannel()).dispatch_all([]) == []
