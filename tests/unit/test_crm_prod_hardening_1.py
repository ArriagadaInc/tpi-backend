"""Pruebas dedicadas de CRM-PROD-HARDENING-1 (AC-1 a AC-5)."""

from __future__ import annotations

import re
import threading
import time
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.attachments.storage import S3AttachmentStorage
from app.auth.models import AuthenticatedUser, UserRole
from app.config import Settings
from app.database.errors import DatabaseAppError
from app.models.lead_state import LeadStateConflictError
from app.notifications.sns import SnsLeadEventPublisher, _sns_subject
from app.repositories.solicitud_repository import SolicitudRepository
from app.web.main import _web_env_label
from app.web.submission_idempotency import SubmissionDeduplicator
from tests.unit.test_web_app import (
    _build_app,
    _build_client,
    _extract_csrf,
    _FakeAuthProvider,
    _FakeWebService,
    _login,
)

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")


def _actor(role: str = "ceo") -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}@example.com",
        display_name=f"User {role}",
        role=cast(UserRole, role),
    )


# ---------------------------------------------------------------------------
# AC-5: etiquetas dinamicas (sin hardcodear DEV).
# ---------------------------------------------------------------------------


def test_web_env_label_derives_from_environment() -> None:
    assert _web_env_label("aws-dev") == "Ambiente DEV"
    assert _web_env_label("local") == "Ambiente Local"
    assert _web_env_label("testing") == "Ambiente Pruebas"
    assert _web_env_label("production") == ""


def test_sns_subject_derives_from_event_environment() -> None:
    assert _sns_subject("aws-dev") == "[TPI DEV] Nuevo lead recibido"
    assert _sns_subject("production") == "[TPI] Nuevo lead recibido"
    assert _sns_subject("local") == "[TPI LOCAL] Nuevo lead recibido"
    assert _sns_subject("testing") == "[TPI TEST] Nuevo lead recibido"


# ---------------------------------------------------------------------------
# AC-2: timeouts acotados en S3/SNS/PostgreSQL.
# ---------------------------------------------------------------------------


def test_sns_publisher_builds_client_with_bounded_timeouts() -> None:
    with patch("app.notifications.sns.boto3.client") as client_factory:
        SnsLeadEventPublisher("arn:aws:sns:us-east-2:821656895812:tpi-dev-lead-created")

    config = client_factory.call_args.kwargs["config"]
    assert config.connect_timeout == 2
    assert config.read_timeout == 4
    assert config.retries == {"max_attempts": 2, "mode": "standard"}


def test_s3_storage_builds_client_with_bounded_timeouts() -> None:
    with patch("app.attachments.storage.boto3.client") as client_factory:
        S3AttachmentStorage(bucket="bucket")

    config = client_factory.call_args.kwargs["config"]
    assert config.connect_timeout == 3
    assert config.read_timeout == 10
    assert config.retries == {"max_attempts": 2, "mode": "standard"}


def test_database_connection_options_include_statement_and_lock_timeouts() -> None:
    settings = Settings(
        _env_file=None,
        APP_ENV="testing",
        DATABASE_HOST="db.local",
        DATABASE_PORT="5432",
        DATABASE_NAME="tpi_test",
        DATABASE_USER="tpi_app",
        DATABASE_SSLMODE="disable",
    )

    params = settings.database_config.connection_parameters()

    assert "statement_timeout=10000" in params["options"]
    assert "lock_timeout=3000" in params["options"]
    signature = settings.database_config.pool_signature()
    assert signature[-2:] == ("10000", "3000")


def test_database_timeout_ms_reject_non_positive_values() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, DATABASE_STATEMENT_TIMEOUT_MS=0)
    with pytest.raises(ValueError):
        Settings(_env_file=None, DATABASE_LOCK_TIMEOUT_MS=-1)


# ---------------------------------------------------------------------------
# AC-3: deduplicador acotado y thread-safe.
# ---------------------------------------------------------------------------


def test_deduplicator_acquire_duplicate_and_release() -> None:
    dedup = SubmissionDeduplicator(ttl_seconds=60, max_size=10)
    key = ("subject", "lead", "token")

    assert dedup.try_acquire(key) is True
    assert dedup.try_acquire(key) is False
    dedup.release(key)
    assert dedup.try_acquire(key) is True


def test_deduplicator_expires_after_ttl() -> None:
    dedup = SubmissionDeduplicator(ttl_seconds=0.01, max_size=10)
    key = ("subject", "lead", "token")

    assert dedup.try_acquire(key) is True
    time.sleep(0.02)
    assert dedup.try_acquire(key) is True


def test_deduplicator_evicts_oldest_when_full() -> None:
    dedup = SubmissionDeduplicator(ttl_seconds=60, max_size=2)

    dedup.try_acquire(("s", "l", "1"))
    dedup.try_acquire(("s", "l", "2"))
    dedup.try_acquire(("s", "l", "3"))

    # "1" (la mas antigua) fue desalojada; "2" y "3" siguen retenidas.
    assert dedup.try_acquire(("s", "l", "2")) is False
    assert dedup.try_acquire(("s", "l", "3")) is False
    assert dedup.try_acquire(("s", "l", "1")) is True


def test_comment_submission_token_deduplicates_double_click() -> None:
    service = _FakeWebService()
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get(f"/leads/{LEAD_ID}")
    csrf = _extract_csrf(detail.text)
    token = re.search(r'name="submission_token" value="([^"]+)"', detail.text)
    assert token is not None

    data = {
        "csrf_token": csrf,
        "new_comment": "nota unica",
        "submission_token": token.group(1),
        "return_to": "/leads",
    }
    first = client.post(f"/leads/{LEAD_ID}/comments", data=data, follow_redirects=False)
    second = client.post(f"/leads/{LEAD_ID}/comments", data=data, follow_redirects=False)

    assert first.status_code == 303
    assert second.status_code == 303
    assert len(service.comment_appends) == 1


class _FlakyDbService(_FakeWebService):
    """Falla una vez en la persistencia de la nota (F-1)."""

    def __init__(self) -> None:
        super().__init__()
        self._fail_next = True

    def append_lead_comment(self, id_lead, comment_text, *, actor=None):
        if self._fail_next:
            self._fail_next = False
            raise DatabaseAppError("db down", operation="append_lead_comment")
        return super().append_lead_comment(id_lead, comment_text, actor=actor)


def test_comment_submission_token_released_on_db_error() -> None:
    # F-1: una excepcion de BD que sale de _comment_append_text_only no consume el
    # token; el reintento con el mismo submission_token guarda la nota una vez.
    service = _FlakyDbService()
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get(f"/leads/{LEAD_ID}")
    csrf = _extract_csrf(detail.text)
    token = re.search(r'name="submission_token" value="([^"]+)"', detail.text)
    assert token is not None

    data = {
        "csrf_token": csrf,
        "new_comment": "nota reintentada",
        "submission_token": token.group(1),
        "return_to": "/leads",
    }

    with pytest.raises(DatabaseAppError):
        client.post(f"/leads/{LEAD_ID}/comments", data=data, follow_redirects=False)

    retry = client.post(f"/leads/{LEAD_ID}/comments", data=data, follow_redirects=False)

    assert retry.status_code == 303
    assert len(service.comment_appends) == 1


# ---------------------------------------------------------------------------
# AC-4: colision optimista en cambio de estado.
# ---------------------------------------------------------------------------


class _ConflictCursor:
    def __init__(self, *, estado_lead: str) -> None:
        self._lock_row: dict[str, Any] = {
            "estado_lead": estado_lead,
            "motivo_perdida": None,
            "id_persona": "22222222-2222-2222-2222-222222222222",
        }
        self.calls: list[tuple[str, Any]] = []
        self.rowcount = 0
        self._next_fetch: dict[str, Any] | None = None

    def execute(self, sql: str, params: Any = None) -> None:
        self.calls.append((sql, params))
        self.rowcount = 0
        normalized = " ".join(sql.split())
        if "FROM tpi.leads" in normalized and "FOR UPDATE" in normalized:
            self._next_fetch = self._lock_row
        elif "FROM tpi.asignaciones" in normalized:
            self._next_fetch = {"owner": 1}
        elif normalized.startswith("UPDATE ") or normalized.startswith("INSERT "):
            self.rowcount = 1
            self._next_fetch = None
        else:
            self._next_fetch = None

    def fetchone(self) -> dict[str, Any] | None:
        row = self._next_fetch
        self._next_fetch = None
        return row


def test_status_update_raises_conflict_when_expected_state_is_stale() -> None:
    cur = _ConflictCursor(estado_lead="en_seguimiento")
    with pytest.raises(LeadStateConflictError):
        SolicitudRepository._update_lead_status_tx(
            cur,
            LEAD_ID,
            "cerrado",
            actor=_actor("ceo"),
            expected_state="asignado",
            enforce_transition_rules=True,
        )


def test_status_update_does_not_conflict_when_already_at_target() -> None:
    cur = _ConflictCursor(estado_lead="cerrado")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "cerrado",
        actor=_actor("ceo"),
        expected_state="asignado",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "cerrado"


def test_status_update_proceeds_when_expected_state_matches() -> None:
    cur = _ConflictCursor(estado_lead="en_seguimiento")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "reunion_agendada",
        actor=_actor("ceo"),
        expected_state="en_seguimiento",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "en_seguimiento"


def test_status_update_does_not_conflict_with_historical_state_alias() -> None:
    # F-4: la ficha emite expected_state ya normalizado (p. ej. 'asignado' para el
    # codigo historico 'sin_contacto'). Comparar el crudo de BD contra el canonico
    # producia un falso conflicto permanente; deben compararse estados equivalentes.
    cur = _ConflictCursor(estado_lead="sin_contacto")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "en_seguimiento",
        actor=_actor("ceo"),
        expected_state="asignado",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "sin_contacto"


class _ConflictStatusService(_FakeWebService):
    def update_lead_status(
        self,
        id_lead,
        estado_lead,
        *,
        actor=None,
        motivo_perdida=None,
        detalle_perdida=None,
        expected_state=None,
    ):
        if expected_state and expected_state != self._full_detail["estado_lead"]:
            raise LeadStateConflictError(self._full_detail["estado_lead"])
        return super().update_lead_status(
            id_lead,
            estado_lead,
            actor=actor,
            motivo_perdida=motivo_perdida,
            detalle_perdida=detalle_perdida,
            expected_state=expected_state,
        )


def test_status_conflict_returns_409_with_friendly_message() -> None:
    client = _build_client(
        _ConflictStatusService(),
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    _login(client)

    detail = client.get(f"/leads/{LEAD_ID}")
    csrf = _extract_csrf(detail.text)

    response = client.post(
        f"/leads/{LEAD_ID}/status",
        data={
            "csrf_token": csrf,
            "estado_lead": "en_seguimiento",
            "expected_state": "asignado",
        },
        follow_redirects=False,
    )

    assert response.status_code == 409
    assert "cambió de estado" in response.text


def test_tablero_move_conflict_returns_409_json() -> None:
    # F-6: la rama de conflicto del tablero responde 409 JSON con mensaje amable y
    # sin cambiar el estado, igual que la ficha.
    service = _ConflictStatusService()
    client = _build_client(
        service,
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    _login(client)

    detail = client.get(f"/leads/{LEAD_ID}")
    csrf = _extract_csrf(detail.text)

    response = client.post(
        f"/leads/tablero/{LEAD_ID}/mover",
        data={
            "csrf_token": csrf,
            "estado_lead": "en_seguimiento",
            "expected_state": "asignado",
        },
        follow_redirects=False,
    )

    assert response.status_code == 409
    body = response.json()
    assert body["ok"] is False
    assert "cambió de estado" in body["error"]
    assert service._full_detail["estado_lead"] == "nuevo"


# ---------------------------------------------------------------------------
# AC-1: event loop no bloqueante.
# ---------------------------------------------------------------------------


class _SlowStatusService(_FakeWebService):
    def update_lead_status(
        self,
        id_lead,
        estado_lead,
        *,
        actor=None,
        motivo_perdida=None,
        detalle_perdida=None,
        expected_state=None,
    ):
        time.sleep(0.4)
        return super().update_lead_status(
            id_lead,
            estado_lead,
            actor=actor,
            motivo_perdida=motivo_perdida,
            detalle_perdida=detalle_perdida,
            expected_state=expected_state,
        )


def test_slow_status_post_does_not_block_login() -> None:
    # Ambas peticiones comparten un unico portal/event loop (F-2): con TestClient
    # usado como context manager Starlette conserva el portal, de modo que el POST
    # lento (run_in_threadpool) no bloquea el GET /login concurrente. Si se quita
    # run_in_threadpool de lead_status_update, el time.sleep(0.4) corre sobre el
    # loop y este GET tarda ~0.4 s, haciendo fallar la asercion de abajo.
    app = _build_app(
        _SlowStatusService(),
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    with TestClient(app) as client:
        _login(client)

        detail = client.get(f"/leads/{LEAD_ID}")
        csrf = _extract_csrf(detail.text)
        expected_state = re.search(r'name="expected_state" value="([^"]*)"', detail.text)
        assert expected_state is not None

        posted: dict[str, object] = {}

        def _post() -> None:
            posted["response"] = client.post(
                f"/leads/{LEAD_ID}/status",
                data={
                    "csrf_token": csrf,
                    "estado_lead": "en_seguimiento",
                    "expected_state": expected_state.group(1),
                },
                follow_redirects=False,
            )

        thread = threading.Thread(target=_post)
        thread.start()
        time.sleep(0.05)

        start = time.monotonic()
        login = client.get("/login")
        elapsed = time.monotonic() - start

        thread.join()

        assert login.status_code in (200, 307)
        assert elapsed < 0.3


class _SlowConflictStatusService(_ConflictStatusService):
    """Conflicto 409 con lecturas de ficha lentas (F-3: cubre el camino de error)."""

    def get_solicitud_detalle_masked(self, id_lead, *, user=None):
        time.sleep(0.4)
        return super().get_solicitud_detalle_masked(id_lead, user=user)


def test_slow_status_conflict_does_not_block_login() -> None:
    # F-3: el 409 de colision re-renderiza la ficha (_resolve_detail_context) con
    # lecturas de BD; deben correr fuera del event loop igual que el camino feliz.
    app = _build_app(
        _SlowConflictStatusService(),
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    with TestClient(app) as client:
        _login(client)

        detail = client.get(f"/leads/{LEAD_ID}")
        csrf = _extract_csrf(detail.text)

        posted: dict[str, object] = {}

        def _post() -> None:
            posted["response"] = client.post(
                f"/leads/{LEAD_ID}/status",
                data={
                    "csrf_token": csrf,
                    "estado_lead": "en_seguimiento",
                    "expected_state": "asignado",
                },
                follow_redirects=False,
            )

        thread = threading.Thread(target=_post)
        thread.start()
        time.sleep(0.05)

        start = time.monotonic()
        login = client.get("/login")
        elapsed = time.monotonic() - start

        thread.join()

        assert posted["response"].status_code == 409
        assert login.status_code in (200, 307)
        assert elapsed < 0.3
