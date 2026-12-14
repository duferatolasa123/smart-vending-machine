from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.config import settings


class OwnerActivationEmailError(Exception):
    """Raised when an owner activation email cannot be delivered."""


def send_owner_activation_email(
    *,
    recipient_email: str,
    recipient_name: str,
    activation_token: str,
) -> bool:
    """Send an owner activation email, or skip sending in local development."""

    if not settings.smtp_host or not settings.smtp_from_email:
        if settings.environment.strip().lower() == "production":
            raise OwnerActivationEmailError(
                "Owner activation email delivery is not configured."
            )
        return False

    activation_url = (
        f"{settings.frontend_origin.rstrip('/')}/owner/activate"
        f"?token={activation_token}"
    )
    message = EmailMessage()
    message["Subject"] = "Activate your Smart Vending machine owner account"
    message["From"] = settings.smtp_from_email
    message["To"] = recipient_email
    message.set_content(
        f"Hello {recipient_name},\n\n"
        "Your Smart Vending machine ownership account is ready. "
        "Use the link below within 24 hours to create your password:\n\n"
        f"{activation_url}\n\n"
        "If you did not purchase or receive this machine, contact support.\n"
    )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password or "")
            client.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise OwnerActivationEmailError(
            "The owner activation email could not be delivered."
        ) from exc
    return True
