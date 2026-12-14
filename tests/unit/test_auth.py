import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app.auth import ControlAuth
from backend.app.config import Settings
from backend.app.main import create_app

TOKEN = "test-control-token-0123456789"


def headers(token: str = TOKEN, *, ts_ms: int | None = None, nonce: str = "n" * 24):
    return {
        "X-SentinelX-Control-Token": token,
        "X-SentinelX-Timestamp-Ms": str(
            int(time.time() * 1000) if ts_ms is None else ts_ms
        ),
        "X-SentinelX-Nonce": nonce,
    }


def test_control_auth_rejects_wrong_token_and_accepts_valid() -> None:
    auth = ControlAuth(TOKEN)
    assert auth.verify(headers("wrong-token-value-000000"))[0] is False
    assert auth.verify(headers())[0] is True


def test_control_auth_rejects_stale_timestamp_and_replayed_nonce() -> None:
    auth = ControlAuth(TOKEN, max_age_s=30.0)
    now = int(time.time() * 1000)
    stale = headers(ts_ms=now - 120_000, nonce="s" * 24)
    assert auth.verify(stale, now_ms=now) == (False, "stale_control_timestamp")
    good = headers(ts_ms=now, nonce="r" * 24)
    assert auth.verify(good, now_ms=now)[0] is True
    assert auth.verify(good, now_ms=now) == (False, "replayed_control_nonce")


def test_control_auth_inert_when_not_configured() -> None:
    auth = ControlAuth("")
    assert auth.configured is False
    assert auth.verify({})[0] is True


def test_api_requires_token_for_control_posts_when_configured() -> None:
    client = TestClient(
        create_app(Settings(transport="mock", control_token=TOKEN))
    )
    denied = client.post(
        "/api/proposals", json={"linear_mps": 0.1, "angular_rps": 0.0}
    )
    assert denied.status_code == 401

    allowed = client.post(
        "/api/proposals",
        json={"linear_mps": 0.1, "angular_rps": 0.0},
        headers=headers(nonce="a" * 24),
    )
    assert allowed.status_code == 200

    replay = client.post(
        "/api/proposals",
        json={"linear_mps": 0.1, "angular_rps": 0.0},
        headers=headers(nonce="a" * 24),
    )
    assert replay.status_code == 401

    stop_denied = client.post("/api/safety/emergency-stop")
    assert stop_denied.status_code == 401
    stop = client.post(
        "/api/safety/emergency-stop", headers=headers(nonce="b" * 24)
    )
    assert stop.status_code == 200
    assert stop.json()["safety_state"] == "E_STOP"

    reset_denied = client.post(
        "/api/safety/reset", json={"confirm": True, "reason": "x"}
    )
    assert reset_denied.status_code == 401


def test_api_reads_stay_open_and_websocket_requires_query_token() -> None:
    client = TestClient(
        create_app(Settings(transport="mock", control_token=TOKEN))
    )
    assert client.get("/api/health").status_code == 200

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/telemetry") as websocket:
            websocket.receive_json()

    with client.websocket_connect(
        f"/ws/telemetry?control_token={TOKEN}"
    ) as websocket:
        assert websocket.receive_json()["type"] == "snapshot"


def test_short_control_token_is_rejected_by_settings() -> None:
    with pytest.raises(ValueError):
        Settings(control_token="short")
