"""Notification error types."""

from __future__ import annotations


class NotifyError(Exception):
    """Base class for notification failures."""


class UnknownChannelError(NotifyError):
    """Raised when a notification targets a channel that is not registered."""


class ChannelRegistrationError(NotifyError):
    """Raised when a channel cannot be registered."""
