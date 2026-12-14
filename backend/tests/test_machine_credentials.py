import hashlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.routers.mcu import _authenticate


def test_machine_token_is_checked_against_machine_hash() -> None:
    token = "machine-secret-token"
    machine = SimpleNamespace(
        machine_token_hash=hashlib.sha256(token.encode()).hexdigest()
    )

    _authenticate(machine, token)


def test_machine_token_cannot_be_reused_for_another_machine() -> None:
    token = "machine-secret-token"
    other_machine = SimpleNamespace(
        machine_token_hash=hashlib.sha256(b"different-token").hexdigest()
    )

    with pytest.raises(HTTPException) as error:
        _authenticate(other_machine, token)

    assert error.value.status_code == 401


def test_unprovisioned_machine_credentials_are_unavailable() -> None:
    with pytest.raises(HTTPException) as error:
        _authenticate(SimpleNamespace(machine_token_hash=None), "token")

    assert error.value.status_code == 503
