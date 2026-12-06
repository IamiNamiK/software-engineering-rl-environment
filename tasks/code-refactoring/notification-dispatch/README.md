# Refactor notification dispatch into a channel registry

`notify.Dispatcher` routes notifications to delivery channels. Today it accepts a fixed
set of channel objects, performs exactly one delivery attempt, and has no way to add a
channel at runtime. Notifications are also lost silently when a transport fails.

Refactor the dispatcher into a registry with a retry policy. The existing channel
contract, data models, and exception types must stay compatible.

## Target API

```python
from notify import Dispatcher, Notification

dispatcher = Dispatcher(
    email_channel,
    sms_channel,
    max_attempts=3,
    retry_delay_seconds=0.25,
    sleep=None,          # injectable for tests; defaults to time.sleep
)
dispatcher.register(webhook_channel)
dispatcher.available_channels()        # ["email", "sms", "webhook"]
report = dispatcher.dispatch(notification)
reports = dispatcher.dispatch_all(notifications)
```

### Construction and registration

- `Dispatcher(*channels, max_attempts=3, retry_delay_seconds=0.0, sleep=None)`.
- Each channel is any object with a non-empty string `name` and a callable
  `send(notification)` method. The `notify.channels.Channel` protocol documents this.
- Registering an object that violates the contract raises `ChannelRegistrationError`.
- Registering a name twice, including via the constructor, raises
  `ChannelRegistrationError`. The first registration stays active.
- `available_channels()` returns the registered names in sorted order.

### Dispatching

- `dispatch(notification)` resolves `notification.channel` by name and calls
  `channel.send(notification)`.
- A notification for an unregistered channel raises `UnknownChannelError`.
- Delivery is retried up to `max_attempts` total attempts. Any exception raised by the
  channel counts as a failed attempt.
- Between failed attempts, call `self._sleep(retry_delay_seconds)` only when the delay is
  greater than zero. Do not sleep after the final attempt or after a success.
- Return a `DeliveryReport` with:
  - `event_id` and `channel` copied from the notification;
  - `delivered=True` if any attempt succeeded, otherwise `False`;
  - `attempts` equal to the number of attempts actually made;
  - `errors` as a tuple of strings formatted `"<ExceptionType>: <message>"` for every
    failed attempt, in order.
- `dispatch_all(notifications)` dispatches in input order and returns the reports in the
  same order. It propagates `UnknownChannelError` immediately.

### Validation

Raise `ValueError` when:

- `max_attempts` is not a positive integer (booleans are not integers);
- `retry_delay_seconds` is negative or not numeric;
- `sleep` is provided but not callable.

## Behavior that must not regress

- A registered channel receives the original `Notification` object, not a copy.
- A successful delivery on the first attempt reports `attempts=1` and `errors=()`.
- `notify.models.Notification` and `notify.models.DeliveryReport` keep their current
  fields and remain immutable dataclasses.

## Constraints

- Python 3.10+ standard library only.
- `from notify import Dispatcher, Notification` must keep working.
- Do not add third-party dependencies or change the channel protocol.
