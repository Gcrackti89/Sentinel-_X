import time

import pytest
from pydantic import ValidationError

from backend.app.config import Settings
from backend.app.schemas.commands import EmergencyStopCommand, ProposalCommand
from backend.app.services.mock_supervisor import MockSafetySupervisor


def command(
    *,
    request_id: str = "a" * 32,
    sequence: int = 1,
    created_at_ms: int = 100_000,
    expires_at_ms: int = 100_500,
    linear_mps: float = 0.2,
) -> ProposalCommand:
    return ProposalCommand(
        request_id=request_id,
        sequence=sequence,
        created_at_ms=created_at_ms,
        expires_at_ms=expires_at_ms,
        linear_mps=linear_mps,
        angular_rps=0.0,
    )


def supervisor_at(now_ms: int = 100_000, clearance_m: float = 10.0):
    safety = MockSafetySupervisor(Settings())
    safety.update_safety_telemetry(clearance_m, now_ms)
    return safety


def test_approves_valid_unique_command() -> None:
    safety = supervisor_at()

    decision = safety.submit(command(), now_ms=100_100)

    assert (decision.decision, decision.reason) == ("approved", "validated")


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"created_at_ms": 99_000}, "stale"),
        ({"expires_at_ms": 100_100}, "expired"),
        ({"linear_mps": 1.1}, "linear_limit"),
        ({"created_at_ms": 101_500, "expires_at_ms": 102_000}, "future_dated"),
    ],
)
def test_rejects_stale_expired_out_of_bounds_and_future_commands(
    fields, reason
) -> None:
    safety = supervisor_at()

    decision = safety.submit(command(**fields), now_ms=100_200)

    assert (decision.decision, decision.reason) == ("rejected", reason)


def test_rejects_replayed_request_and_nonincreasing_sequence() -> None:
    safety = supervisor_at()
    first = safety.submit(command(), now_ms=100_100)

    duplicate_id = safety.submit(command(sequence=2), now_ms=100_100)
    stale_sequence = safety.submit(
        command(request_id="b" * 32, sequence=1), now_ms=100_100
    )

    assert first.decision == "approved"
    assert duplicate_id.reason == "duplicate_request_id"
    assert stale_sequence.reason == "stale_sequence"


def test_estop_latches_and_rejects_subsequent_motion() -> None:
    safety = MockSafetySupervisor(Settings())
    stop = EmergencyStopCommand(
        request_id="c" * 32,
        sequence=2,
        created_at_ms=int(time.time() * 1000),
    )

    decision = safety.emergency_stop(stop)
    motion = command(
        request_id="d" * 32,
        sequence=3,
        created_at_ms=int(time.time() * 1000),
        expires_at_ms=int(time.time() * 1000) + 500,
    )

    assert decision.decision == "approved"
    assert safety.state == "E_STOP"
    assert safety.submit(motion).reason == "emergency_stop_latched"


def test_watchdog_requires_explicit_recovery_after_heartbeat(monkeypatch) -> None:
    safety = MockSafetySupervisor(Settings(watchdog_timeout_s=1.0))
    safety.update_safety_telemetry(10.0, int(time.time() * 1000))
    monkeypatch.setattr(time, "monotonic", lambda: 5.0)
    safety._last_heartbeat = 3.0

    assert safety.state == "DEGRADED"

    safety.heartbeat(now_monotonic=5.0, now_ms=int(time.time() * 1000))
    assert safety.state == "DEGRADED"

    assert safety.request_recovery(True)
    assert safety.state == "READY"


def test_rejects_malformed_and_nonfinite_proposals() -> None:
    with pytest.raises(ValidationError):
        command(request_id="bad")
    with pytest.raises(ValidationError):
        command(linear_mps=float("nan"))


def test_watchdog_cannot_clear_emergency_stop() -> None:
    safety = MockSafetySupervisor(Settings(watchdog_timeout_s=0.01))
    safety.emergency_stop(
        EmergencyStopCommand(
            request_id="e" * 32,
            sequence=1,
            created_at_ms=int(time.time() * 1000),
        )
    )

    safety.heartbeat()

    assert safety.state == "E_STOP"


def test_rejects_motion_without_fresh_clearance_telemetry() -> None:
    safety = supervisor_at(now_ms=98_000)

    decision = safety.submit(command(), now_ms=100_000)

    assert decision.reason == "sensor_stale"
    assert safety.state == "DEGRADED"


def test_rejects_motion_that_exceeds_observed_stopping_clearance() -> None:
    safety = supervisor_at(clearance_m=0.3)

    decision = safety.submit(command(), now_ms=100_100)

    assert decision.reason == "unsafe_clearance"


def test_rejects_invalid_transport_configuration() -> None:
    with pytest.raises(ValueError):
        Settings(transport="fallback")
    with pytest.raises(ValueError):
        Settings(qnx_port=8766, qnx_estop_port=8766)
    with pytest.raises(ValueError):
        Settings(max_linear_mps=1.1)
    with pytest.raises(ValueError):
        Settings(max_angular_rps=1.6)
