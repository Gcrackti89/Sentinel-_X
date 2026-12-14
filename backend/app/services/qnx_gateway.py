import asyncio
import json
import time
import uuid
from typing import Protocol

from pydantic import ValidationError

from backend.app.config import Settings
from backend.app.schemas.commands import (
    Decision,
    EmergencyStopCommand,
    GatewayPing,
    GatewayPong,
    ProposalCommand,
)


class TransportError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "transport_error",
        retryable: bool = False,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.details = details or {}

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "message": str(self),
            "retryable": self.retryable,
            "details": dict(self.details),
        }


class CommandTransport(Protocol):
    @property
    def mode(self) -> str: ...

    @property
    def state(self) -> str: ...

    async def submit(self, command: ProposalCommand) -> Decision: ...

    async def emergency_stop(self, command: EmergencyStopCommand) -> Decision: ...


class MockTransport:
    """Explicit development transport; never selected as a QNX fallback."""

    mode = "mock"

    def __init__(self, supervisor) -> None:
        self.supervisor = supervisor

    @property
    def state(self) -> str:
        return self.supervisor.state

    async def submit(self, command: ProposalCommand) -> Decision:
        return self.supervisor.submit(command)

    async def emergency_stop(self, command: EmergencyStopCommand) -> Decision:
        return self.supervisor.emergency_stop(command)


class QnxTcpTransport:
    """TCP framing/client only; all movement decisions come from QNX."""

    mode = "qnx"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._reported_state = "UNKNOWN"
        self._last_sequence = 0
        self._connection_state = "unknown"
        self._last_heartbeat_ms: int | None = None
        self._last_safetyd_state_ms: int | None = None
        self._consecutive_failures = 0
        self._reconnection_attempts = 0
        self._last_error: dict[str, object] | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None

    @property
    def state(self) -> str:
        return self._reported_state

    @property
    def connection_status(self) -> dict[str, object]:
        connected = self._connection_state == "connected"
        return {
            "state": self._connection_state,
            "connected": connected,
            "gateway_connected": connected,
            "safetyd_state": self._reported_state,
            "safetyd_valid": self._reported_state != "UNKNOWN",
            "last_heartbeat_ms": self._last_heartbeat_ms,
            "last_safetyd_state_ms": self._last_safetyd_state_ms,
            "consecutive_failures": self._consecutive_failures,
            "reconnection_attempts": self._reconnection_attempts,
            "last_error": self._last_error,
        }

    async def start(self) -> None:
        if self._heartbeat_task is None or self._heartbeat_task.done():
            self._heartbeat_task = asyncio.create_task(
                self._heartbeat_loop(), name="sentinelx-qnx-heartbeat"
            )

    async def close(self) -> None:
        task = self._heartbeat_task
        self._heartbeat_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def heartbeat(self) -> dict[str, object]:
        """Check gateway reachability; this is not a safety authorization."""
        now_ms = int(time.time() * 1000)
        ping = GatewayPing(
            version=1,
            type="gateway_ping",
            request_id=uuid.uuid4().hex,
            sequence=0,
            created_at_ms=now_ms,
        )
        encoded = json.dumps(
            ping.model_dump(mode="json"), separators=(",", ":"), allow_nan=False
        ).encode("utf-8") + b"\n"
        if len(encoded) > self._settings.max_frame_bytes:
            error = TransportError(
                "outbound heartbeat exceeds configured frame limit",
                code="frame_too_large",
                details={"frame_bytes": len(encoded)},
            )
            self._mark_failure(error, reconnection_attempt=True)
            return self.connection_status
        writer: asyncio.StreamWriter | None = None
        try:
            async with asyncio.timeout(self._settings.gateway_timeout_s):
                reader, writer = await asyncio.open_connection(
                    self._settings.qnx_host,
                    self._settings.qnx_port,
                    limit=self._settings.max_frame_bytes,
                )
                writer.write(encoded)
                await writer.drain()
                response_line = await reader.readline()
            if (
                not response_line.endswith(b"\n")
                or len(response_line) > self._settings.max_frame_bytes
            ):
                raise TransportError(
                    "missing, unterminated or oversized gateway heartbeat response",
                    code="heartbeat_invalid_response",
                    retryable=True,
                    details={"response_bytes": len(response_line)},
                )
            try:
                response = GatewayPong.model_validate_json(response_line)
            except ValidationError as exc:
                raise TransportError(
                    "QNX gateway returned an invalid heartbeat response",
                    code="heartbeat_invalid_response",
                    details={"validation_error": str(exc)},
                ) from exc
            if (
                response.request_id != ping.request_id
                or response.sequence != ping.sequence
            ):
                raise TransportError(
                    "gateway heartbeat response does not match request",
                    code="heartbeat_correlation_mismatch",
                    details={
                        "expected_request_id": ping.request_id,
                        "response_request_id": response.request_id,
                    },
                )
        except TransportError as exc:
            self._mark_failure(exc, reconnection_attempt=True)
            return self.connection_status
        except TimeoutError:
            error = TransportError(
                "QNX gateway heartbeat timed out",
                code="heartbeat_timeout",
                retryable=True,
                details={
                    "host": self._settings.qnx_host,
                    "port": self._settings.qnx_port,
                },
            )
            self._mark_failure(error, reconnection_attempt=True)
            return self.connection_status
        except (OSError, ValueError, asyncio.LimitOverrunError) as exc:
            error = TransportError(
                f"QNX gateway heartbeat failed: {exc}",
                code="heartbeat_connection_failed",
                retryable=True,
                details={
                    "host": self._settings.qnx_host,
                    "port": self._settings.qnx_port,
                },
            )
            self._mark_failure(error, reconnection_attempt=True)
            return self.connection_status
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass

        self._mark_connected(heartbeat=True)
        return self.connection_status

    async def submit(self, command: ProposalCommand) -> Decision:
        return await self._exchange(command.model_dump(mode="json"))

    async def emergency_stop(self, command: EmergencyStopCommand) -> Decision:
        return await self._exchange(
            command.model_dump(mode="json"), emergency_stop=True
        )

    async def _exchange(
        self, request: dict[str, object], emergency_stop: bool = False
    ) -> Decision:
        sequence = request.get("sequence")
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
            raise TransportError(
                "outbound sequence is invalid",
                code="invalid_sequence",
                details={"sequence": sequence},
            )
        if sequence <= self._last_sequence:
            raise TransportError(
                "outbound sequence is not increasing",
                code="sequence_replay",
                details={"sequence": sequence, "last_sequence": self._last_sequence},
            )
        self._last_sequence = sequence

        encoded = json.dumps(request, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        ) + b"\n"
        if len(encoded) > self._settings.max_frame_bytes:
            raise TransportError(
                "outbound gateway frame exceeds configured limit",
                code="frame_too_large",
                details={
                    "frame_bytes": len(encoded),
                    "max_frame_bytes": self._settings.max_frame_bytes,
                },
            )
        writer: asyncio.StreamWriter | None = None
        started = time.monotonic()
        port = (
            self._settings.qnx_estop_port
            if emergency_stop
            else self._settings.qnx_port
        )
        try:
            async with asyncio.timeout(self._settings.gateway_timeout_s):
                reader, writer = await asyncio.open_connection(
                    self._settings.qnx_host,
                    port,
                    limit=self._settings.max_frame_bytes,
                )
                writer.write(encoded)
                await writer.drain()
                response_line = await reader.readline()
            if (
                not response_line.endswith(b"\n")
                or len(response_line) > self._settings.max_frame_bytes
            ):
                raise TransportError(
                    "missing, unterminated or oversized gateway response",
                    code="invalid_response_frame",
                    retryable=True,
                    details={"response_bytes": len(response_line)},
                )
            try:
                response = Decision.model_validate_json(response_line)
            except ValidationError as exc:
                raise TransportError(
                    "QNX gateway returned a schema-invalid response",
                    code="invalid_response_schema",
                    details={"validation_error": str(exc)},
                ) from exc
            if (
                response.request_id != request["request_id"]
                or response.sequence != sequence
            ):
                raise TransportError(
                    "gateway response does not match request",
                    code="response_correlation_mismatch",
                    details={
                        "expected_request_id": request["request_id"],
                        "response_request_id": response.request_id,
                        "expected_sequence": sequence,
                        "response_sequence": response.sequence,
                    },
                )
            self._reported_state = response.state or "UNKNOWN"
            if response.state:
                self._last_safetyd_state_ms = int(time.time() * 1000)
            self._mark_connected()
            return response
        except TransportError as exc:
            self._mark_failure(exc)
            raise
        except TimeoutError as exc:
            error = TransportError(
                "QNX gateway exchange timed out",
                code="exchange_timeout",
                retryable=True,
                details={"port": port},
            )
            self._mark_failure(error)
            raise error from exc
        except (OSError, ValueError, asyncio.LimitOverrunError) as exc:
            error = TransportError(
                f"QNX gateway exchange failed: {exc}",
                code="exchange_failed",
                retryable=True,
                details={"port": port},
            )
            self._mark_failure(error)
            raise error from exc
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass
            _ = time.monotonic() - started

    async def _heartbeat_loop(self) -> None:
        delay_s = self._settings.gateway_heartbeat_interval_s
        while True:
            await self.heartbeat()
            if self._connection_state == "connected":
                delay_s = self._settings.gateway_heartbeat_interval_s
            else:
                delay_s = min(
                    max(delay_s * 2.0, self._settings.gateway_heartbeat_interval_s),
                    10.0,
                )
            await asyncio.sleep(delay_s)

    def _mark_connected(self, *, heartbeat: bool = False) -> None:
        self._connection_state = "connected"
        if heartbeat:
            self._last_heartbeat_ms = int(time.time() * 1000)
        self._consecutive_failures = 0
        self._last_error = None

    def _mark_failure(
        self, error: TransportError, *, reconnection_attempt: bool = False
    ) -> None:
        self._connection_state = "disconnected"
        self._reported_state = "UNKNOWN"
        self._consecutive_failures += 1
        if reconnection_attempt:
            self._reconnection_attempts += 1
        self._last_error = error.as_dict()
