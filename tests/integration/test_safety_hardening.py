import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.schemas.commands import ProposalCommand
from backend.app.services.mock_supervisor import MockSafetySupervisor
from backend.app.services.qnx_gateway import QnxTcpTransport


def _decision_server(payload_state: str | None):
    async def handle(reader, writer) -> None:
        request = json.loads(await reader.readline())
        response = {
            "version": 1,
            "type": "decision",
            "request_id": request["request_id"],
            "sequence": request["sequence"],
            "decision": "approved",
            "reason": "validated",
        }
        if payload_state is not None:
            response["state"] = payload_state
        writer.write(json.dumps(response).encode() + b"\n")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    return handle


async def _exchange(state: str | None):
    server = await asyncio.start_server(
        _decision_server(state), "127.0.0.1", 0
    )
    port = server.sockets[0].getsockname()[1]
    transport = QnxTcpTransport(
        Settings(transport="qnx", qnx_port=port, qnx_estop_port=port + 1)
    )
    now = int(time.time() * 1000)
    command = ProposalCommand(
        request_id="c" * 32,
        sequence=1,
        created_at_ms=now,
        expires_at_ms=now + 500,
        linear_mps=0.1,
        angular_rps=0.0,
    )
    try:
        decision = await transport.submit(command)
    finally:
        server.close()
        await server.wait_closed()
    return transport, decision


@pytest.mark.asyncio
async def test_gateway_decision_state_is_propagated() -> None:
    transport, decision = await _exchange("CAUTION")
    assert decision.state == "CAUTION"
    assert transport.state == "CAUTION"
    status = transport.connection_status
    assert status["safetyd_state"] == "CAUTION"
    assert status["safetyd_valid"] is True
    assert status["gateway_connected"] is True
    assert status["last_safetyd_state_ms"] is not None


@pytest.mark.asyncio
async def test_missing_gateway_state_reports_unknown_not_healthy() -> None:
    transport, decision = await _exchange(None)
    assert decision.state is None
    assert transport.state == "UNKNOWN"
    assert transport.connection_status["safetyd_valid"] is False


@pytest.mark.asyncio
async def test_failed_exchange_clears_stale_safetyd_state() -> None:
    transport, _ = await _exchange("NORMAL")
    assert transport.state == "NORMAL"
    now = int(time.time() * 1000)
    command = ProposalCommand(
        request_id="d" * 32,
        sequence=2,
        created_at_ms=now,
        expires_at_ms=now + 500,
        linear_mps=0.1,
        angular_rps=0.0,
    )
    with pytest.raises(Exception):
        await transport.submit(command)
    assert transport.state == "UNKNOWN"
    assert transport.connection_status["safetyd_valid"] is False


def test_api_rejects_malformed_missing_and_nonfinite_input() -> None:
    client = TestClient(create_app(Settings(transport="mock")))
    assert client.post("/api/proposals", json={}).status_code == 422
    assert (
        client.post(
            "/api/proposals",
            json={"linear_mps": "fast", "angular_rps": 0.0},
        ).status_code
        == 422
    )
    nan_response = client.post(
        "/api/proposals",
        content='{"linear_mps": NaN, "angular_rps": 0.0}',
        headers={"Content-Type": "application/json"},
    )
    assert nan_response.status_code == 422
    malformed = client.post(
        "/api/proposals",
        content="{not json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 422


@pytest.mark.asyncio
async def test_concurrent_mock_submits_are_serialized_safely() -> None:
    safety = MockSafetySupervisor(Settings())
    safety.update_safety_telemetry(10.0, int(time.time() * 1000))
    now = int(time.time() * 1000)
    commands = [
        ProposalCommand(
            request_id=f"{i:032x}",
            sequence=i + 1,
            created_at_ms=now,
            expires_at_ms=now + 500,
            linear_mps=0.1,
            angular_rps=0.0,
        )
        for i in range(8)
    ]
    decisions = await asyncio.gather(
        *(asyncio.to_thread(safety.submit, c, now + 10) for c in commands)
    )
    assert len(decisions) == 8
    assert all(d.decision in {"approved", "rejected"} for d in decisions)
    approved = [d for d in decisions if d.decision == "approved"]
    assert approved
    assert safety.state in {"READY", "DEGRADED"}
