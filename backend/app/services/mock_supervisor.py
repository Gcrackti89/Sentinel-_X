import math
import time
from collections import deque
from typing import Literal

from backend.app.config import Settings
from backend.app.schemas.commands import Decision, EmergencyStopCommand, ProposalCommand


class MockSafetySupervisor:
    """Host-only test double. This is not the QNX safety supervisor."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._state = "READY"
        self._last_sequence = 0
        self._last_heartbeat = time.monotonic()
        self._recent_ids: set[str] = set()
        self._id_order: deque[str] = deque()
        self._sensor_timestamp_ms = 0
        self._sensor_clearance_m = 0.0
        self._sensor_valid = False

    @property
    def state(self) -> str:
        self._check_watchdog()
        return self._state

    def heartbeat(
        self, now_monotonic: float | None = None, now_ms: int | None = None
    ) -> None:
        now = time.monotonic() if now_monotonic is None else now_monotonic
        self._check_watchdog(now_ms)
        self._last_heartbeat = now

    def inject_watchdog_timeout(self) -> None:
        """Host-test fault injection; this is not a QNX watchdog operation."""
        if self._state not in {"E_STOP", "FAULT"}:
            self._last_heartbeat = (
                time.monotonic() - self._settings.watchdog_timeout_s - 0.001
            )

    def inject_fault(self) -> None:
        """Host-test fault injection; an E-stop latch always retains priority."""
        if self._state != "E_STOP":
            self._state = "FAULT"

    def request_recovery(
        self, recovery_authorized: bool, now_ms: int | None = None
    ) -> bool:
        """Explicit mock-only recovery; it cannot clear an emergency-stop latch."""
        request_now = int(time.time() * 1000) if now_ms is None else now_ms
        if (
            not recovery_authorized
            or self._state not in {"DEGRADED", "FAULT"}
            or not self._sensor_is_fresh(request_now)
        ):
            return False
        self._state = "READY"
        self._last_heartbeat = time.monotonic()
        return True

    def update_safety_telemetry(
        self, obstacle_clearance_m: float, timestamp_ms: int, valid: bool = True
    ) -> None:
        self._sensor_valid = (
            valid
            and math.isfinite(obstacle_clearance_m)
            and obstacle_clearance_m >= 0
            and obstacle_clearance_m <= self._settings.max_sensor_range_m
            and timestamp_ms > 0
        )
        self._sensor_clearance_m = obstacle_clearance_m
        self._sensor_timestamp_ms = timestamp_ms

    def submit(self, command: ProposalCommand, now_ms: int | None = None) -> Decision:
        request_now = int(time.time() * 1000) if now_ms is None else now_ms
        self._check_watchdog(request_now)
        if command.request_id in self._recent_ids:
            return self._reject(command, "duplicate_request_id")
        self._remember_id(command.request_id)
        if self._state == "E_STOP":
            return self._reject(command, "emergency_stop_latched")
        if self._state == "FAULT":
            return self._reject(command, "fault_latched")
        if self._state == "DEGRADED":
            reason = (
                "sensor_stale"
                if not self._sensor_is_fresh(request_now)
                else "watchdog_expired"
            )
            return self._reject(command, reason)
        if not self._trusted_clock(request_now):
            self._state = "FAULT"
            return self._reject(command, "clock_unavailable")
        if command.sequence <= self._last_sequence:
            return self._reject(command, "stale_sequence")
        if command.created_at_ms > request_now + self._settings.max_clock_skew_ms:
            return self._reject(command, "future_dated")
        if request_now - command.created_at_ms > self._settings.max_command_age_ms:
            return self._reject(command, "stale")
        if request_now >= command.expires_at_ms:
            return self._reject(command, "expired")
        if abs(command.linear_mps) > self._settings.max_linear_mps:
            return self._reject(command, "linear_limit")
        if abs(command.angular_rps) > self._settings.max_angular_rps:
            return self._reject(command, "angular_limit")
        if not self._sensor_is_fresh(request_now):
            self._state = "DEGRADED"
            return self._reject(command, "sensor_stale")
        stopping_distance = (
            self._settings.minimum_clearance_m
            + abs(command.linear_mps) * self._settings.max_actuation_delay_s
            + command.linear_mps**2 / (2 * self._settings.assumed_deceleration_mps2)
        )
        if self._sensor_clearance_m < stopping_distance:
            return self._reject(command, "unsafe_clearance")
        self._last_sequence = command.sequence
        return self._decision(command, "approved", "validated")

    def emergency_stop(self, command: EmergencyStopCommand) -> Decision:
        self._state = "E_STOP"
        return Decision(
            version=1,
            type="decision",
            request_id=command.request_id,
            sequence=command.sequence,
            decision="approved",
            reason="emergency_stop_latched",
        )

    def _check_watchdog(self, now_ms: int | None = None) -> None:
        if self._state in {"E_STOP", "FAULT"}:
            return
        sensor_now = int(time.time() * 1000) if now_ms is None else now_ms
        if (
            time.monotonic() - self._last_heartbeat > self._settings.watchdog_timeout_s
            or not self._sensor_is_fresh(sensor_now)
        ):
            self._state = "DEGRADED"

    def _sensor_is_fresh(self, now_ms: int) -> bool:
        return (
            self._sensor_valid
            and self._sensor_timestamp_ms <= now_ms + self._settings.max_clock_skew_ms
            and now_ms - self._sensor_timestamp_ms <= self._settings.max_sensor_age_ms
        )

    def _trusted_clock(self, now_ms: int) -> bool:
        return now_ms > 0

    def _remember_id(self, request_id: str) -> None:
        self._recent_ids.add(request_id)
        self._id_order.append(request_id)
        if len(self._id_order) > 2048:
            self._recent_ids.discard(self._id_order.popleft())

    @staticmethod
    def _decision(
        command: ProposalCommand,
        decision: Literal["approved", "rejected"],
        reason: str,
    ) -> Decision:
        return Decision(
            version=1,
            type="decision",
            request_id=command.request_id,
            sequence=command.sequence,
            decision=decision,
            reason=reason,
        )

    def _reject(self, command: ProposalCommand, reason: str) -> Decision:
        return self._decision(command, "rejected", reason)
