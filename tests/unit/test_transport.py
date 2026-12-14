import asyncio
import json
import time

import pytest

from backend.app.config import Settings
from backend.app.schemas.commands import EmergencyStopCommand, ProposalCommand
from backend.app.services.qnx_gateway import QnxTcpTransport


@pytest.mark.asyncio
async def test_qnx_transport_routes_estop_to_its_priority_port() -> None:
    received: list[tuple[str, dict[str, object]]] = []

    def handler_for(path: str):
        async def handle(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            request = json.loads(await reader.readline())
            received.append((path, request))
            response = {
                "version": 1,
                "type": "decision",
                "request_id": request["request_id"],
                "sequence": request["sequence"],
                "decision": "approved",
                "reason": "validated",
            }
            writer.write(json.dumps(response).encode() + b"\n")
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        return handle

    normal_server = await asyncio.start_server(
        handler_for("normal"), "127.0.0.1", 0
    )
    emergency_server = await asyncio.start_server(
        handler_for("emergency"), "127.0.0.1", 0
    )
    settings = Settings(
        transport="qnx",
        qnx_port=normal_server.sockets[0].getsockname()[1],
        qnx_estop_port=emergency_server.sockets[0].getsockname()[1],
    )
    transport = QnxTcpTransport(settings)
    now = int(time.time() * 1000)
    motion = ProposalCommand(
        request_id="a" * 32,
        sequence=1,
        created_at_ms=now,
        expires_at_ms=now + 500,
        linear_mps=0.1,
        angular_rps=0.0,
    )
    stop = EmergencyStopCommand(
        request_id="b" * 32,
        sequence=2,
        created_at_ms=now,
    )
    try:
        assert (await transport.submit(motion)).decision == "approved"
        assert (await transport.emergency_stop(stop)).decision == "approved"
    finally:
        normal_server.close()
        emergency_server.close()
        await normal_server.wait_closed()
        await emergency_server.wait_closed()

    assert [path for path, _ in received] == ["normal", "emergency"]
    assert received[0][1]["type"] == "proposal"
    assert received[1][1]["type"] == "emergency_stop"


@pytest.mark.asyncio
async def test_gateway_heartbeat_validates_correlated_ping_pong() -> None:
    received: list[dict[str, object]] = []

    async def handle(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        request = json.loads(await reader.readline())
        received.append(request)
        response = {
            "version": 1,
            "type": "gateway_pong",
            "request_id": request["request_id"],
            "sequence": 0,
            "status": "alive",
        }
        writer.write(json.dumps(response).encode() + b"\n")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    transport = QnxTcpTransport(
        Settings(
            transport="qnx",
            qnx_port=server.sockets[0].getsockname()[1],
            qnx_estop_port=server.sockets[0].getsockname()[1] + 1,
        )
    )
    try:
        status = await transport.heartbeat()
    finally:
        server.close()
        await server.wait_closed()

    assert status["connected"] is True
    assert received[0]["type"] == "gateway_ping"
    assert received[0]["sequence"] == 0


@pytest.mark.asyncio
async def test_gateway_heartbeat_rejects_mismatched_correlation() -> None:
    async def handle(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await reader.readline()
        response = {
            "version": 1,
            "type": "gateway_pong",
            "request_id": "f" * 32,
            "sequence": 0,
            "status": "alive",
        }
        writer.write(json.dumps(response).encode() + b"\n")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    transport = QnxTcpTransport(
        Settings(
            transport="qnx",
            qnx_port=server.sockets[0].getsockname()[1],
            qnx_estop_port=server.sockets[0].getsockname()[1] + 1,
        )
    )
    try:
        status = await transport.heartbeat()
    finally:
        server.close()
        await server.wait_closed()

    assert status["connected"] is False
    assert status["last_error"]["code"] == "heartbeat_correlation_mismatch"


@pytest.mark.asyncio
async def test_gateway_heartbeat_loop_reconnects_after_listener_returns() -> None:
    async def unused_handler(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        writer.close()
        await writer.wait_closed()

    reservation = await asyncio.start_server(unused_handler, "127.0.0.1", 0)
    port = reservation.sockets[0].getsockname()[1]
    reservation.close()
    await reservation.wait_closed()
    transport = QnxTcpTransport(
        Settings(
            transport="qnx",
            qnx_port=port,
            qnx_estop_port=port + 1,
            gateway_timeout_s=0.1,
            gateway_heartbeat_interval_s=0.01,
        )
    )

    async def wait_until(predicate) -> None:
        async with asyncio.timeout(1.0):
            while not predicate():
                await asyncio.sleep(0.005)

    await transport.start()
    server: asyncio.Server | None = None
    try:
        await wait_until(
            lambda: transport.connection_status["reconnection_attempts"] >= 1
        )

        async def pong_handler(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            request = json.loads(await reader.readline())
            response = {
                "version": 1,
                "type": "gateway_pong",
                "request_id": request["request_id"],
                "sequence": 0,
                "status": "alive",
            }
            writer.write(json.dumps(response).encode() + b"\n")
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(pong_handler, "127.0.0.1", port)
        await wait_until(lambda: transport.connection_status["connected"])
    finally:
        await transport.close()
        if server is not None:
            server.close()
            await server.wait_closed()

    assert transport.connection_status["reconnection_attempts"] >= 1
    assert transport.connection_status["last_heartbeat_ms"] is not None
