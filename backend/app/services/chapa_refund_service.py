from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import quote, urlparse

import httpx

from app.config import settings


class ChapaRefundError(Exception):
    """A Chapa refund request or verification could not be completed."""


@dataclass(frozen=True)
class ChapaRefundResult:
    reference: str
    status: str


def _configuration() -> tuple[str, str]:
    secret = settings.chapa_secret_key.strip()
    base_url = settings.chapa_base_url.rstrip("/")
    parsed = urlparse(base_url)
    if not secret:
        raise ChapaRefundError("Chapa refund credentials are not configured.")
    if parsed.scheme != "https" or parsed.hostname != "api.chapa.co":
        raise ChapaRefundError("Chapa refund API must use the official HTTPS endpoint.")
    if settings.chapa_mode.strip().lower() not in {"test", "live"}:
        raise ChapaRefundError("Chapa mode is not configured for refunds.")
    return secret, base_url


def _data_status(payload: Any) -> tuple[dict[str, Any], str]:
    if not isinstance(payload, dict) or str(payload.get("status", "")).lower() != "success":
        raise ChapaRefundError("Chapa did not accept the refund operation.")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ChapaRefundError("Chapa returned an incomplete refund response.")
    status = str(data.get("status", "")).strip().lower()
    if status not in {"initiated", "processing", "refunded", "reversed"}:
        raise ChapaRefundError("Chapa returned an unknown refund status.")
    return data, status


def request_chapa_refund(
    *,
    transaction_reference: str,
    amount: Decimal,
    request_reference: str,
    reason: str,
    order_number: str,
) -> ChapaRefundResult:
    """Request a full or partial refund to the original Chapa payment method."""
    secret, base_url = _configuration()
    if amount <= 0:
        raise ChapaRefundError("Refund amount must be positive.")
    if not transaction_reference.strip() or not request_reference.strip():
        raise ChapaRefundError("Refund references are missing.")

    url = f"{base_url}/refund/{quote(transaction_reference, safe='')}"
    body = {
        "amount": format(amount.quantize(Decimal("0.01")), ".2f"),
        "reason": reason[:250],
        "reference": request_reference[:150],
        "meta[order_number]": order_number[:50],
    }
    try:
        response = httpx.post(
            url,
            data=body,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=20.0,
        )
        response.raise_for_status()
        data, status = _data_status(response.json())
    except httpx.HTTPStatusError as exc:
        raise ChapaRefundError(
            f"Chapa rejected the refund request (HTTP {exc.response.status_code})."
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ChapaRefundError("Chapa refund request outcome is unknown.") from exc

    reference = data.get("ref_id")
    if not isinstance(reference, str) or not reference.strip():
        raise ChapaRefundError("Chapa response did not include a refund reference.")
    return ChapaRefundResult(reference=reference.strip()[:150], status=status)


def verify_chapa_refund(refund_reference: str) -> ChapaRefundResult:
    """Read the latest Chapa status for an accepted refund request."""
    secret, base_url = _configuration()
    if not refund_reference.strip():
        raise ChapaRefundError("Chapa refund reference is missing.")
    url = f"{base_url}/refund/{quote(refund_reference, safe='')}/verify"
    try:
        response = httpx.get(
            url,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=20.0,
        )
        response.raise_for_status()
        data, status = _data_status(response.json())
    except httpx.HTTPStatusError as exc:
        raise ChapaRefundError(
            f"Chapa refund verification failed (HTTP {exc.response.status_code})."
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ChapaRefundError("Chapa refund status is temporarily unavailable.") from exc

    reference = data.get("ref_id")
    if not isinstance(reference, str) or not reference.strip():
        reference = refund_reference
    return ChapaRefundResult(reference=reference.strip()[:150], status=status)
