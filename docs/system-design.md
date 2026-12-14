# System Design

## Runtime boundaries

The host application has three independent runtime concerns:

1. **Proposal generation:** AI modules produce finite, bounded velocity
   candidates from simulated sensor readings. There is no supervisor or
   actuator reference in the AI orchestrator.
2. **Decision forwarding:** FastAPI assigns request IDs, monotonically
   increasing sequence numbers, and short expiries. It submits requests
   exclusively through the configured transport.
3. **Decision authority:** The explicitly selected host mock validates during
   development, or the QNX gateway returns the independent QNX supervisor's
   decision. In QNX mode an unavailable/invalid reply is a service error, never
   an approval and never a switch to mock.

The React dashboard is an operator client, not part of the safety boundary.
REST handles state reads and commands; WebSocket broadcasts bounded event
history/live updates. Event backlog overflow closes the subscriber with a
resynchronization signal rather than silently presenting a complete history.

## Host robotics simulation

The host-only simulator uses a NumPy-backed differential-drive model, circle
obstacles, and a vectorized 2D ray/circle LiDAR scan. Sensor readings include
the robot pose, obstacle clearance, and fixed-angle range measurements. The
world supports dynamic obstacle/destination changes and deterministic scenario
seeds.

`SimulationWorld.step` requires an approved decision whose request ID and
sequence match the exact proposal. Each active simulation tick runs a fresh
agent cycle and submits its new proposal through the configured safety
transport; the previous velocity is not replayed as a new authorization. In
mock mode this is authorization by the explicitly labelled host development
double, not QNX. Simulation controls are unavailable in QNX mode until real
target telemetry and actuation integration exist.

## Scenario catalog

The simulation exposes ten fixed-seed scenarios: normal motion, an obstacle
appearing in front, excessive velocity, stale sensors, perception disconnect,
duplicate command, invalid numeric command, watchdog timeout, emergency stop,
and explicit fault recovery. Fault injection is host-test-only; the mock
supervisor cannot clear an emergency-stop latch. These scenarios do not claim
QNX execution or validate physical robot response.

## Safety state model

The QNX state transitions are:

```text
STOP (boot) ── fresh health + local recovery ──► NORMAL ◄──► CAUTION
   ▲                                       │           │
   ├── watchdog/sensor/clearance failure ──┴───────────┘
   ├── emergency stop (latched)
   └── explicit local recovery + fresh health ──► NORMAL

NORMAL/CAUTION ── clock/internal fault ──► FAULT (latched)
FAULT ── explicit local recovery + fresh health ──► NORMAL
```

An E-stop or failed safety condition does not clear on a heartbeat. Recovery is
accepted only from the separately configured local recovery PID and only while
sensor data and watchdog state are fresh. Physical output inhibition, the
trusted health and recovery producers, and target fault-reset workflow remain
deployment integrations.

## Availability and bounded resources

* Host command/event history is memory bounded. WebSocket subscriber queues
  have a fixed capacity and overflow forces a reconnect/resync.
* Host-to-QNX requests have a 1024-byte maximum and a total exchange timeout.
* QNX gateway reads a maximum frame, applies an absolute frame deadline, and
  uses a fixed-size IPC structure.
* The gateway separates normal and E-stop listeners. The E-stop listener is
  assigned a higher QNX real-time thread priority. It fails startup if the
  required scheduling configuration cannot be established.
* QNX supervisor receives fixed-size messages and uses no dynamic allocation
  in its validator/state/watchdog path. The accepted-request replay ring is
  bounded to 256 IDs.

These are design limits, not target WCET or end-to-end latency measurements.
Priority assignments, channel access rights, clock error, message quotas, and
hardware behavior must be validated on the deployment target.

## Failure behavior

| Failure | Expected behavior |
|---|---|
| Invalid/stale/duplicate/out-of-range proposal | Explicit rejection; no approval |
| QNX gateway absent, timeout, malformed/mismatched response | HTTP 503; no mock fallback |
| QNX telemetry unavailable | State reports `null`; telemetry/agent endpoints fail explicitly |
| E-stop latch active | Normal movement rejected; only authorized local recovery can clear it |
| Watchdog expires | QNX state latches STOP; motion approvals are inhibited |
| No approved proposals before agent timeout | QNX state latches STOP |
| WebSocket queue overflows | Client receives resync signal and reconnects |
| Mock mode selected | All results are development mock results, not QNX evidence |

## Current omissions

There is no physical robot driver or supervisor-to-actuator output implementation,
trusted clock provisioning, QNX health/telemetry producer, authenticated
transport, QNX build image, QEMU launch profile, or safety certification
evidence. The simulation and mock transport cannot validate these integrations.
