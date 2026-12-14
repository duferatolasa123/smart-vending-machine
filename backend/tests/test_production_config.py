import pytest

from app.config import Settings


def production_settings(**overrides):
    values = {
        "environment": "production",
        "database_url": "postgresql+psycopg://user:password@db:5432/vending",
        "secret_key": "a-production-secret-key-that-is-long-enough",
        "chapa_secret_key": "CHASECK_LIVE_EXAMPLE",
        "chapa_mode": "live",
        "chapa_webhook_secret": "a-webhook-secret-that-is-long-enough-123",
        "chapa_callback_url": "https://api.example.com/api/payments/chapa/callback",
        "chapa_return_url": "https://store.example.com/payment/result",
        "frontend_origin": "https://store.example.com",
        **overrides,
    }
    return Settings(**values)


def test_production_requires_owner_activation_email_configuration() -> None:
    with pytest.raises(ValueError, match="SMTP_HOST and SMTP_FROM_EMAIL"):
        production_settings()


def test_production_accepts_complete_email_configuration() -> None:
    configured = production_settings(
        smtp_host="smtp.example.com",
        smtp_from_email="noreply@example.com",
    )

    assert configured.environment == "production"
    assert configured.smtp_host == "smtp.example.com"
