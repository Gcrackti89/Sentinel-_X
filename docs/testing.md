# Testing Strategy

## Host tests

Run focused API, validator, watchdog, and fault-priority tests:

```powershell
python -m pytest tests\unit tests\integration -q
```

Run lint:

```powershell
python -m ruff check backend ai simulation tests
```

Host tests cover schema rejection, linear/angular bounds, stale/expired/future
commands, duplicate IDs and sequence numbers, E-stop latch priority, watchdog
degradation/recovery, stopping-clearance telemetry, priority-port routing,
API behavior, and explicit QNX-mode failure without fallback.

`tests/unit/test_ai_agents.py` separately covers perception validation and
hazard detection, navigation proposal shape, risk scoring/stale telemetry,
recovery behavior, strict agent-command validation, sequence/event tracking,
and agent timeout safe-stop behavior. These tests exercise proposal generation
only; they do not prove QNX approval or physical robot safety.

`tests/unit/test_simulation.py` covers exact differential-drive straight/arc
integration, ray/circle LiDAR ranges, repeatable seeded sensor noise, collision
clearance, environment changes, and all ten fault/normal scenarios. World
integration tests require an approved decision matched to the proposal ID and
sequence before updating position. Mock-only watchdog and recovery injections
are explicitly not QNX results.

## Portable C++ tests and simulator

With GNU Make and a host C++17 compiler (Linux, WSL, or another supported host):

```sh
make -C qnx host-test host-simulator
```

The harness covers valid proposals, velocity/acceleration limits, close
obstacles, stale monotonic sensor data, duplicate IDs/sequences, malformed JSON,
NaN, health and proposal-activity timeouts, emergency-stop latching, explicit
recovery, and bounded virtual-robot stepping. The simulator is an in-process host double; it does not
connect to `sentinel-safetyd` over QNX IPC.

These tests do not compile QNX-specific IPC/socket APIs or establish QNX
compatibility.

## QNX target tests required

On an installed QNX SDP 8.0 environment, first inspect the installed compiler
and API documentation. Supply its target variant, variant-selection option,
supported C++ flags, and gateway socket link flags to the Makefile. Do not copy
an example variant from another environment. Record the toolchain version and
target, then run target tests for:

* QNX native message size, channel access, timeout, and disconnect behavior.
* Independent E-stop listener priority under a saturated normal proposal
  workload.
* Clock unavailable, clock skew, stale command, duplicate ID/sequence, malformed
  and oversized frames.
* Watchdog timeout while NORMAL/CAUTION and verified safe actuator output.
* E-stop latch persistence, recovery-process authorization, and fault handling.
* QEMU scheduling and timing under CPU/network load, then corresponding
  hardware tests for the physical E-stop and drive response.

No QNX or QEMU result is claimed until these tests are actually run there.

## Audit results (2026-12-13)

### Environment and commands

| Area | Environment / command | Result |
| --- | --- | --- |
| Python | Python 3.12.10 project virtual environment | Supported host runtime |
| Python tests | `.\.venv\Scripts\python.exe -m pytest -q` | 55 passed; one Starlette/httpx deprecation warning |
| Python lint | `.\.venv\Scripts\python.exe -m ruff check .` | Passed after two line-length fixes |
| Python dependencies | `.\.venv\Scripts\python.exe -m pip check` | No broken requirements |
| Python syntax | `.\.venv\Scripts\python.exe -m compileall -q ai backend simulation` | Passed |
| API / WebSocket integration | `python -m pytest tests\integration\test_api.py -q` | 13 passed |
| Scenario/fault tests | `python -m pytest tests\unit\test_simulation.py -q` | 12 passed |
| Transport / schema tests | `python -m pytest tests\unit\test_transport.py tests\unit\test_configuration.py -q` | 8 passed |
| Frontend | Node 26.15.0, npm 11.21.3; `npm run build` | TypeScript and Vite production build passed |
| Frontend dependencies | `npm ls --depth=0` | All declared packages resolved |
| Browser smoke | Desktop and mobile Playwright checks | Five pages plus Start/Pause/Reset/scenario/E-stop exercised; fresh reload had zero console errors/warnings; API requests returned 200 |
| Portable C++ | WSL2 x86_64, GNU g++ 15.2.0; `make host-test host-simulator HOST_CXX=g++` | Safety test harness passed; host simulator ran eight steps |
| QNX build gate | `make qnx` in WSL without SDK-derived flags | Refused to build because target configuration is unavailable |
| QNX / QEMU | SDK/compiler paths and QEMU command checked | Not installed; no target verification |

The Python suite emits a non-failing `StarletteDeprecationWarning` because
Starlette's `TestClient` currently uses `httpx`; dependency installation is
otherwise consistent. This warning is not evidence of a test failure.

### Host C++ performance measurement

The benchmark is compiled with GNU C++17 and `-O2`. Run it with
`make -C qnx host-benchmark HOST_CXX=g++`. It measures the portable C++ safety
core only. Validation is the supervisor's in-process `Process` call; framed
message processing includes the bounded JSON parser, `Process`, and bounded
decision formatter. It excludes TCP, QNX `MsgSend`/`MsgReceive`, target
scheduling, and actuators.

One 10,000-iteration run on Linux x86_64 under WSL2 with GNU g++ 15.2.0
produced the following results during the 2026-12-13 audit:

| Measurement | Observed result |
| --- | ---: |
| Command validation p50 / p95 / p99 | 1.182 / 2.004 / 2.164 microseconds |
| Framed message processing p50 / p95 / p99 | 1.783 / 3.016 / 3.807 microseconds |
| Injected over-limit commands rejected | 10,000 / 10,000 |
| Configured watchdog timeout | 2,000 ms |
| Watchdog fault detection elapsed time | 1,999.594 ms |
| Process CPU utilization (`/usr/bin/time -v`) | 6% average |
| User / system CPU time | 0.09 s / 0.04 s |
| Maximum resident set size | 4,584 KiB |
| Total elapsed process time | 2.08 s |

The elapsed time includes the deliberate two-second watchdog wait. These are
single-run host measurements, not QNX WCET, acceptance thresholds, or a
prediction of target performance. Repeat with the target toolchain and load
before drawing real-time conclusions.

## End-to-end safety boundary audit

In host mode, the API calls the configured supervisor before `SimulationWorld`
can advance. The world independently requires an `approved` decision with the
same request ID and sequence; API integration tests verify motion advances
after approval and does not advance after watchdog/E-stop rejection. In QNX
mode, the Python client transports proposals only and treats unavailable,
invalid, or mismatched gateway responses as errors. No target execution test
was possible; the target actuator path is not implemented. Thus the host
no-bypass tests do not prove QNX IPC or physical safety.

The host mock is deliberately not a behaviorally identical target model: it
does not enforce the C++ core's acceleration limits or `CAUTION` state, and it
does not latch every unsafe-clearance rejection into `STOP`. Host test success
must not be interpreted as target decision parity.
