# Safety Model

## Authority

The intended QNX safety supervisor is the only software component allowed to
authorize target motion. AI agents, FastAPI, the dashboard, simulation, and any
cloud API can only create or forward movement proposals. They cannot write
actuator outputs. A QNX executor/driver that consumes approved commands is not
implemented in this repository.

## Safe states

The supervisor uses `NORMAL`, `CAUTION`, `STOP`, and `FAULT`. It starts in
latched `STOP` and permits motion only after fresh trusted telemetry and an
explicit authorized startup recovery. `CAUTION` permits motion only within
reduced velocity limits. Watchdog expiry, stale telemetry, or insufficient
stopping clearance latches `STOP`; clock/internal errors latch `FAULT`. Neither
state is cleared by a subsequent heartbeat.

On the QNX target, the agent-activity watchdog is refreshed only by an
approved proposal or authorized recovery; sensor heartbeats cannot keep it
alive. If proposal activity stops while the robot may still be moving, it
latches `STOP`.

Emergency stop latches `STOP` and raises the accepted sequence floor so older
queued proposals cannot be applied after recovery. Clearing `STOP` or `FAULT`
requires an explicit local recovery request from the separately configured
recovery process, a fresh sensor snapshot, and a live watchdog. A generic
recovery request never clears an emergency-stop latch; only the distinct
`EmergencyStopReset` request from that same recovery process, with the same
freshness and watchdog conditions, may clear it. Network clients can send
neither request: the TCP gateway forwards only proposals and emergency stops.
The current QNX prototype has no actuator driver, so these decisions do not
yet apply a physical safe stop.

## Validation invariants

1. Fixed upper bounds on frame, message, and processing work.
2. Reject invalid, stale, duplicate, out-of-order, non-finite, and out-of-range
   commands; never clamp malformed commands into approval.
3. Require a valid trusted clock for timestamp-based freshness checks.
4. Require QNX-local sensor freshness measured against target-side monotonic
   time; calculate stopping clearance from measured range, velocity, assumed
   braking, and actuation delay. Host/AI sensor values are not safety authority.
5. Enforce linear/angular velocity and acceleration bounds. `CAUTION` also
   enforces reduced speed limits.
6. Fail closed on IPC/TCP timeout, malformed/mismatched response, missing
   telemetry, watchdog expiry, or unknown supervisor state.
7. Update the accepted sequence, bounded replay window, and motion history
   only after a proposal is approved.
8. Give E-stop independent priority and retain its latch across normal command
   handling.

## Watchdog and fault policy

The supervisor expects both trusted health/telemetry refresh and approved
proposal activity within configured deadlines. Either timeout inhibits motion
and requires explicit local recovery. Recovery agents can propose a stop or
recovery maneuver; they cannot clear QNX fault/E-stop state.

## Development versus deployment

`mock` mode runs a host-only test double to develop the API, agents, and user
interface. Mock approvals are not QNX approvals. `qnx` mode communicates with
the configured gateway and has no mock fallback. Neither mode provides a
physical safety-rated E-stop, certified safety function, hardware driver,
network identity, or target hazard analysis.

The host mock is not a behaviorally identical port of the QNX core: it does
not implement target acceleration limits or the `CAUTION` state, and it does
not latch every unsafe-clearance rejection into `STOP`. Its state labels also
differ. Use it only for host API/UI development and tests, not as evidence of
target safety behavior.

### Host mock vs target core divergence matrix (F-06)

Intentional differences are kept explicit; do not "fix" the mock to match
the target (or vice versa) without a reviewed engineering decision.

| Dimension | Host mock (`mock_supervisor.py`) | Portable C++ core (`qnx/safetyd/`) |
|---|---|---|
| Startup | Starts `READY` (fail-open for dev) | Starts latched `Stop`; needs heartbeat + authorized recovery |
| Acceleration limits | None | Rejects > 0.8 m/s² linear / > 2.0 rad/s² angular vs last accepted |
| CAUTION | No CAUTION state or speed cap | Clearance ≤ 1.0 m → `Caution`; caps 0.25 m/s, 0.5 rad/s |
| Unsafe clearance | Rejects proposal only (`unsafe_clearance`), state unchanged | Latches `Stop`; explicit recovery required |
| Watchdog/stale | Latches `DEGRADED` (one caller-driven watchdog) | Latches `Stop` (separate sensor + agent watchdogs) |
| Recovery | Single `request_recovery` from `DEGRADED/FAULT`; cannot clear E-stop; no E-stop reset API | Split paths: `Recovery` (never clears E-stop) vs PID-gated `EmergencyStopReset` |
| State vocabulary | `READY/DEGRADED/FAULT/E_STOP` | `Normal/Caution/Stop/Fault` (reported as `NORMAL/CAUTION/STOP/FAULT`) |

### Supervisor state reporting (F-04) and liveness (F-08)

Decision frames carry an additive optional `state` field
(`NORMAL/CAUTION/STOP/FAULT`); receivers without it report `UNKNOWN` and
must treat that as not-healthy (fail closed on *approval*, situational
awareness only). Host and portable-core implementations are updated and
host-tested; QNX target runtime remains **unverified** until exercised on
SDP 8.0 (see `docs/QNX_TARGET_VALIDATION_PLAN.md`).

Gateway reachability (TCP ping answered by the gateway process) is reported
separately from safetyd validity: a connected gateway with dead safetyd
shows `gateway_connected=true` but `safetyd_valid=false` /
`safetyd_state=UNKNOWN`. Never report a healthy supervisor merely because
TCP connects.

In the host mock, only a completed agent cycle refreshes the agent watchdog;
manual proposals and sensor refreshes do not. Expiry latches `DEGRADED`, and a
subsequent heartbeat cannot restore `READY`. An explicit host-only recovery
request with fresh sensor data is required. The mock recovery endpoint rejects
an active E-stop latch.

## Verification still required

Robot-specific safe velocity and obstacle limits; timing budgets and WCET;
clock trust and synchronization error; QNX priority/scheduling/resource
configuration; IPC permissions and overflow behavior; actuator brake behavior;
physical E-stop wiring; fault reset procedure; and all safety certification
or regulatory obligations.
