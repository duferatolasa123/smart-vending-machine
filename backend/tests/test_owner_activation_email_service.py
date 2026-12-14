import smtplib

import pytest

from app.config import settings
from app.services.owner_activation_email_service import (
    OwnerActivationEmailError,
    send_owner_activation_email,
)


def test_activation_email_is_skipped_without_smtp_in_development(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "smtp_from_email", None)

    assert send_owner_activation_email(
        recipient_email="owner@example.com",
        recipient_name="Test Owner",
        activation_token="token-123",
    ) is False


def test_activation_email_contains_owner_activation_link(monkeypatch) -> None:
    sent_messages = []

    class FakeSmtp:
        def __init__(self, host, port, timeout):
            assert host == "smtp.example.com"
            assert port == 587
            assert timeout == 15

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self):
            pass

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_use_tls", True)
    monkeypatch.setattr(settings, "frontend_origin", "https://app.example.com")
    monkeypatch.setattr("smtplib.SMTP", FakeSmtp)

    assert send_owner_activation_email(
        recipient_email="owner@example.com",
        recipient_name="Test Owner",
        activation_token="token-123",
    ) is True
    assert len(sent_messages) == 1
    assert sent_messages[0]["To"] == "owner@example.com"
    assert "https://app.example.com/owner/activate?token=token-123" in (
        sent_messages[0].get_content()
    )


def test_activation_email_failure_is_reported(monkeypatch) -> None:
    class BrokenSmtp:
        def __init__(self, *args, **kwargs):
            raise smtplib.SMTPException("connection failed")

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@example.com")
    monkeypatch.setattr("smtplib.SMTP", BrokenSmtp)

    with pytest.raises(OwnerActivationEmailError):
        send_owner_activation_email(
            recipient_email="owner@example.com",
            recipient_name="Test Owner",
            activation_token="token-123",
        )
