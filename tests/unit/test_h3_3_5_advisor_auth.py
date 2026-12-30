"""Unit tests for the H3.3.5 advisor_id auth extension.

Covers the parser contract: ``advisor_id`` is parsed only for ``advisor`` identities,
is optional/ignored for every other role, and a malformed value fails closed to ``None``
without breaking login or logging the raw value.
"""

from __future__ import annotations

import json
import logging
from uuid import UUID

import pytest
from argon2 import PasswordHasher

from app.auth import AuthConfigurationError, SimpleDevAuth
from app.config import Settings

ADVISOR_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


def _hasher() -> PasswordHasher:
    return PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)


def _settings(secret: str) -> Settings:
    return Settings(
        APP_ENV="aws-dev",
        AUTH_ENABLED=True,
        AUTH_MODE="simple-dev",
        AUTH_USERS_JSON=secret,
    )


def _secret(role: str, *, advisor_id: object = "MISSING") -> str:
    entry = {
        "subject": f"subject-{role}",
        "username": f"user-{role}",
        "display_name": f"User {role}",
        "role": role,
        "password_hash": _hasher().hash("password"),
    }
    if advisor_id != "MISSING":
        entry["advisor_id"] = advisor_id
    return json.dumps({"users": [entry]})


def _advisor_id(secret: str, username: str) -> UUID | None:
    provider = SimpleDevAuth(_settings(secret), hasher=_hasher())
    result = provider.authenticate(username, "password")
    assert result.status == "authenticated"
    assert result.user is not None
    return result.user.advisor_id


def test_non_advisor_roles_ignore_advisor_id() -> None:
    # Backward compatible: a non-advisor entry carrying advisor_id ignores it.
    # ceo (Socio) se excluye: desde CRM-PROD-AJUSTES-B-2 (AC-2) tambien resuelve
    # advisor_id para abrir su calendario personal en /agenda.
    for role in ("tester", "admin", "executive", "operations", "readonly", "cto"):
        user_id = _advisor_id(_secret(role, advisor_id=str(ADVISOR_ID)), f"user-{role}")
        assert user_id is None


def test_ceo_with_advisor_id_is_parsed() -> None:
    # CRM-PROD-AJUSTES-B-2 (AC-2): un Socio en simple-dev con advisor_id lo resuelve.
    user_id = _advisor_id(_secret("ceo", advisor_id=str(ADVISOR_ID)), "user-ceo")
    assert user_id == ADVISOR_ID


def test_advisor_with_valid_advisor_id_is_parsed() -> None:
    user_id = _advisor_id(_secret("advisor", advisor_id=str(ADVISOR_ID)), "user-advisor")
    assert user_id == ADVISOR_ID


def test_advisor_without_advisor_id_fails_closed() -> None:
    # No advisor_id key at all -> None (D4: empty portfolio, not global access).
    user_id = _advisor_id(_secret("advisor"), "user-advisor")
    assert user_id is None


def test_advisor_with_malformed_advisor_id_fails_closed() -> None:
    user_id = _advisor_id(_secret("advisor", advisor_id="not-a-uuid"), "user-advisor")
    assert user_id is None


def test_advisor_with_non_string_advisor_id_fails_closed() -> None:
    user_id = _advisor_id(_secret("advisor", advisor_id={"id": str(ADVISOR_ID)}), "user-advisor")
    assert user_id is None


def test_malformed_advisor_id_does_not_break_login() -> None:
    provider = SimpleDevAuth(_settings(_secret("advisor", advisor_id="garbage")), hasher=_hasher())
    result = provider.authenticate("user-advisor", "password")
    assert result.status == "authenticated"
    assert result.user is not None
    assert result.user.advisor_id is None


def test_duplicate_usernames_still_rejected() -> None:
    entry = {
        "subject": "s1",
        "username": "dup",
        "display_name": "Dup",
        "role": "advisor",
        "advisor_id": str(ADVISOR_ID),
        "password_hash": _hasher().hash("password"),
    }
    secret = json.dumps({"users": [entry, dict(entry)]})
    with pytest.raises(AuthConfigurationError, match="Duplicate auth username"):
        SimpleDevAuth(_settings(secret), hasher=_hasher())


def test_malformed_advisor_id_warning_identifies_subject_not_secret(
    caplog: pytest.LogCaptureFixture,
) -> None:
    raw_value = "not-a-uuid-raw-secret-value"
    caplog.set_level(logging.WARNING, logger="tpi.auth")

    SimpleDevAuth(_settings(_secret("advisor", advisor_id=raw_value)), hasher=_hasher())

    records = [r for r in caplog.records if r.name == "tpi.auth" and r.levelno == logging.WARNING]
    assert records
    combined = " ".join(r.getMessage() for r in records)
    # The warning identifies the entry by its stable subject...
    assert "subject-advisor" in combined
    # ...but never logs the raw advisor_id value, the hash or the secret payload.
    assert raw_value not in combined
    assert "password" not in combined.lower()
    assert "argon2" not in combined.lower()
