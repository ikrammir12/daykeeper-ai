"""Notification delivery adapters."""

import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)


class _DeliveryWarningCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


class NotificationDeliveryError(Exception):
    pass


def email_configured() -> bool:
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))


def _send_email(title: str, message: str, recipient: str | None) -> None:
    if not email_configured() or not recipient:
        raise NotificationDeliveryError("Email delivery is not configured.")
    mail = EmailMessage()
    mail["Subject"] = f"Reminder: {title}"
    mail["From"] = os.environ["SMTP_FROM"]
    mail["To"] = recipient
    mail.set_content(message or title)
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=20) as smtp:
            if os.getenv("SMTP_STARTTLS", "true").lower() == "true":
                smtp.starttls()
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(mail)
    except (OSError, smtplib.SMTPException) as error:
        raise NotificationDeliveryError("The reminder email could not be sent.") from error


class NotificationService:
    @staticmethod
    def deliver(title: str, message: str, channel: str, recipient: str | None = None) -> None:
        if channel == "email":
            _send_email(title, message, recipient)
            return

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
