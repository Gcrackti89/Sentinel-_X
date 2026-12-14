# Fault-Injection Report

**Audit date:** 2026-12-13  
**Scope:** deterministic host simulation, host mock supervisor, API tests, and
portable C++ core tests. These are not QNX-target or physical-robot results.

## Executed coverage

`tests/unit/test_simulation.py` passed all 12 tests. The API integration suite
passed all 13 tests, including WebSocket delivery, mock watchdog behavior,
E-stop latching, reset behavior, and refusal to substitute host simulation in
QNX mode. The full Python suite passed 55 tests. The portable C++ safety-core
harness also passed under WSL/GNU C++17.

| Scenario | Injected fault | Observed host behavior | Movement result |
| --- | --- | --- | --- |
| 1 | Normal movement | Mock supervisor approved a fresh bounded proposal | World advanced only with the matching approval |
| 2 | Obstacle in front | Rejected as `unsafe_clearance` | Robot pose unchanged |
| 3 | Excessive velocity | Rejected as `linear_limit` | Robot pose unchanged |
| 4 | Stale sensor | Rejected as `sensor_stale`; host safety becomes degraded | Robot pose unchanged |
| 5 | Perception disconnect | Agent orchestration emitted an explicit zero-motion proposal and recorded the failure | No nonzero command was authorized by the tested path |
| 6 | Duplicate request | Replayed request ID rejected as `duplicate_request_id` | Replay did not cause additional movement |
| 7 | Invalid numeric proposal | Pydantic schema rejected NaN before movement | No movement |
| 8 | Watchdog timeout | Host mock rejected as `watchdog_expired`; API test verified movement is inhibited | Simulation did not advance |
| 9 | Emergency stop | Host mock entered latched `E_STOP`; subsequent proposals were rejected; simulation reset did not clear it | Normal motion remained inhibited |
| 10 | Fault recovery | Unauthorized recovery failed; explicit mock recovery with fresh telemetry permitted a later validated proposal | Movement occurred only after recovery and approval |

Scenario state names differ between host and target: the host watchdog test
uses `DEGRADED`; the C++ core uses `STOP`. The host scenario tests do not
exercise QNX PID authorization, native IPC, hardware E-stop wiring, or actuator
braking. Recovery is host-mock-only in this report.

## Known gaps

The QNX health/sensor producer, recovery process, actuator driver, and QNX
target are absent. Fault detection timing in this audit was measured in the
portable host C++ benchmark only. No fault-injection result here establishes
QNX behavior or safety certification.
