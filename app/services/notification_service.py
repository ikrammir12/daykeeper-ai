"""Notification delivery adapters."""

import asyncio
import logging

logger = logging.getLogger(__name__)


class _DeliveryWarningCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


class NotificationDeliveryError(Exception):
    pass


class NotificationService:
    @staticmethod
    def deliver(title: str, message: str, channel: str) -> None:
        if channel == "console":
            logger.info("REMINDER: %s | %s", title, message)
            return

        if channel != "desktop":
            raise NotificationDeliveryError(
                f"Unsupported notification channel: {channel}"
            )

        warning_capture = _DeliveryWarningCapture()
        root_logger = logging.getLogger()
        root_logger.addHandler(warning_capture)
        try:
            from desktop_notifier import DesktopNotifier

            notifier = DesktopNotifier(app_name="Daykeeper AI")
            asyncio.run(
                notifier.send(
                    title=title,
                    message=message or title,
                )
            )
        except Exception as error:
            raise NotificationDeliveryError(
                "Desktop notification could not be scheduled. Check that Windows "
                "notifications are enabled and the desktop-notifier package is installed."
            ) from error
        finally:
            root_logger.removeHandler(warning_capture)

        # desktop-notifier reports some native dispatch failures through logging
        # instead of raising an exception. Convert those warnings into retryable errors.
        if warning_capture.messages:
            raise NotificationDeliveryError(
                "Desktop notification dispatch warning: "
                + "; ".join(warning_capture.messages)[:1500]
            )
