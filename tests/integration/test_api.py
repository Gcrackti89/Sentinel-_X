from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def test_mock_api_proposes_then_estop_blocks_motion() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    response = client.post(
        "/api/proposals", json={"linear_mps": 0.2, "angular_rps": 0.0}
    )
    assert response.status_code == 200
    assert response.json()["decision"]["decision"] == "approved"

    stop = client.post("/api/emergency-stop")
    assert stop.status_code == 200
    assert stop.json()["safety_state"] == "E_STOP"

    rejected = client.post(
        "/api/proposals", json={"linear_mps": 0.1, "angular_rps": 0.0}
    )
    assert rejected.status_code == 200
    assert rejected.json()["decision"]["reason"] == "emergency_stop_latched"


def test_agent_tick_returns_proposals_and_agent_status() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    response = client.post("/api/agents/tick")

    assert response.status_code == 200
    body = response.json()
    assert body["decision"]["decision"] == "approved"
    assert body["agent_command"]["message_type"] == "movement_proposal"
    assert body["agent_command"]["agent_id"] == "recovery"
    assert body["agent_command"]["sequence"] == 1
    assert body["agent_command"]["hazard_information"]
    assert {agent["name"] for agent in body["agents"]} == {
        "perception",
        "navigation",
        "risk",
        "recovery",
    }


def test_qnx_mode_does_not_fall_back_to_mock() -> None:
    client = TestClient(
        create_app(
            Settings(
                transport="qnx",
                qnx_host="127.0.0.1",
                qnx_port=1,
                gateway_timeout_s=0.05,
            )
        )
    )

    assert client.get("/api/health").json()["transport"] == "qnx"
    response = client.post(
        "/api/proposals", json={"linear_mps": 0.1, "angular_rps": 0.0}
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] in {
        "exchange_failed",
        "exchange_timeout",
    }


def test_qnx_mode_does_not_expose_host_simulation_data() -> None:
    client = TestClient(
        create_app(
            Settings(
                transport="qnx",
                qnx_host="127.0.0.1",
                qnx_port=1,
                gateway_timeout_s=0.05,
            )
        )
    )

    assert client.get("/api/state").json()["telemetry"] is None
    telemetry = client.get("/api/telemetry")
    assert telemetry.status_code == 503
    assert client.post("/api/agents/tick").status_code == 503
    assert client.post("/api/simulation/step").status_code == 409


def test_api_rejects_out_of_range_input() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    response = client.post(
        "/api/proposals", json={"linear_mps": 2.0, "angular_rps": 0.0}
    )

    assert response.status_code == 422


def test_simulation_telemetry_advances_after_approved_motion() -> None:
    client = TestClient(create_app(Settings(transport="mock")))
    before = client.get("/api/telemetry").json()

    client.post("/api/proposals", json={"linear_mps": 0.2, "angular_rps": 0.0})
    after = client.get("/api/telemetry").json()

    assert after["x_m"] > before["x_m"]
    assert after["timestamp_ms"] >= before["timestamp_ms"]


def test_mock_watchdog_inhibits_motion_and_stops_simulated_robot() -> None:
    app = create_app(Settings(transport="mock", watchdog_timeout_s=1.0))
    client = TestClient(app)
    command = client.post(
        "/api/proposals", json={"linear_mps": 0.2, "angular_rps": 0.0}
    )
    assert command.json()["decision"]["decision"] == "approved"
    before = client.get("/api/telemetry").json()

    app.state.services["safety"].inject_watchdog_timeout()
    state = client.get("/api/state").json()
    after = client.post("/api/simulation/step").json()

    assert state["safety_state"] == "DEGRADED"
    assert state["telemetry"]["linear_mps"] == 0.0
    assert after["x_m"] == before["x_m"]


def test_new_proposal_cannot_refresh_an_expired_watchdog() -> None:
    app = create_app(Settings(transport="mock", watchdog_timeout_s=1.0))
    client = TestClient(app)
    app.state.services["safety"].inject_watchdog_timeout()

    response = client.post(
        "/api/proposals", json={"linear_mps": 0.2, "angular_rps": 0.0}
    )

    assert response.status_code == 200
    assert response.json()["decision"]["reason"] == "watchdog_expired"
    assert client.get("/api/safety/state").json()["state"] == "DEGRADED"
    assert client.get("/api/telemetry").json()["x_m"] == 0.0

    recovery = client.post(
        "/api/safety/reset",
        json={"confirm": True, "reason": "explicit watchdog recovery"},
    )
    assert recovery.status_code == 200
    assert recovery.json()["safety_state"] == "READY"


def test_backend_routes_cover_state_metrics_and_single_cycle_controls() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    assert client.get("/api/health").json()["transport"] == "mock"
    assert client.get("/api/robot/state").json()["telemetry"] is not None
    assert client.get("/api/agents").json()["available"] is True
    assert (
        client.get("/api/safety/state").json()["authority"]
        == "host_mock_supervisor"
    )
    assert "counters" in client.get("/api/metrics").json()

    started = client.post("/api/robot/start")
    stopped = client.post("/api/robot/stop")
    assert started.status_code == 200
    assert stopped.status_code == 200
    assert stopped.json()["decision"]["decision"] == "approved"
    assert client.get("/api/events").json()


def test_scenario_routes_label_mock_and_refuse_qnx_substitution() -> None:
    mock_client = TestClient(create_app(Settings(transport="mock")))
    listing = mock_client.get("/api/scenarios").json()
    assert listing["simulation_available"] is True
    assert len(listing["scenarios"]) == 10

    result = mock_client.post("/api/scenarios/1/run")
    assert result.status_code == 200
    assert result.json()["mode_label"] == "HOST MOCK — NOT QNX"

    qnx_client = TestClient(
        create_app(
            Settings(
                transport="qnx",
                qnx_host="127.0.0.1",
                qnx_port=1,
                gateway_timeout_s=0.05,
            )
        )
    )
    assert qnx_client.get("/api/scenarios").json()["simulation_available"] is False
    assert qnx_client.post("/api/scenarios/1/run").status_code == 409
    assert qnx_client.post("/api/simulation/reset").status_code == 409


def test_simulation_reset_restores_default_pose_without_clearing_estop() -> None:
    client = TestClient(create_app(Settings(transport="mock")))
    movement = client.post(
        "/api/proposals", json={"linear_mps": 0.2, "angular_rps": 0.0}
    )
    assert movement.json()["decision"]["decision"] == "approved"
    assert client.get("/api/telemetry").json()["x_m"] > 0

    reset = client.post("/api/simulation/reset")
    assert reset.status_code == 200
    assert reset.json()["mode_label"] == "HOST MOCK — NOT QNX"
    assert reset.json()["telemetry"]["x_m"] == 0

    stop = client.post("/api/safety/emergency-stop")
    assert stop.status_code == 200
    reset_while_latched = client.post("/api/simulation/reset")
    assert reset_while_latched.json()["telemetry"]["state"] == "E_STOP"
    assert client.get("/api/safety/state").json()["state"] == "E_STOP"


def test_safety_reset_does_not_clear_latched_emergency_stop() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    stop = client.post("/api/safety/emergency-stop")
    assert stop.status_code == 200
    reset = client.post(
        "/api/safety/reset",
        json={"confirm": True, "reason": "test recovery request"},
    )

    assert reset.status_code == 409
    assert client.get("/api/safety/state").json()["state"] == "E_STOP"


def test_telemetry_websocket_sends_snapshot_telemetry_and_events() -> None:
    client = TestClient(create_app(Settings(transport="mock")))

    with client.websocket_connect("/ws/telemetry") as websocket:
        snapshot = websocket.receive_json()
        assert snapshot["type"] == "snapshot"
        assert snapshot["state"]["transport"] == "mock"

        client.post(
            "/api/proposals",
            json={"linear_mps": 0.1, "angular_rps": 0.0},
        )
        event = websocket.receive_json()
        assert event["type"] == "event"
        assert event["event"]["category"] == "command"

        telemetry = websocket.receive_json()
        assert telemetry["type"] == "telemetry"
        assert telemetry["sensors"]["lidar_ranges_m"]
        assert telemetry["environment"]["destination"]["x_m"] == 10.0
