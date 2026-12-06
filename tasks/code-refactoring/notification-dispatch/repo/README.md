# notify

Notification routing for the platform. Channels implement `send(notification)`.

```python
from notify import Dispatcher, EmailChannel, Notification

dispatcher = Dispatcher(EmailChannel(transport=post_to_mail_gateway))
dispatcher.dispatch(
    Notification(
        event_id="evt-1",
        channel="email",
        recipient="ops@example.com",
        subject="Deploy finished",
        body="Release 2026.02 is live.",
    )
)
```

`EmailChannel`, `SmsChannel`, and `WebhookChannel` accept an injected transport
callable, so the package stays free of network clients.
