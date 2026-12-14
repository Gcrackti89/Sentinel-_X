# SentinelX Engineering Audit Report — 2026-12-13

Independent review of the complete repository (Python host services, AI
agents, simulation, React dashboard, portable C++ safety core, QNX gateway
sources, protocol schemas, tests, and docs). Every claim below is tied to a
command actually run during this audit or to a cited source location.

## Verdict

SentinelX is a host-verified engineering prototype. The host vertical slice
(AI proposals → supervisor approval → simulation/dashboard) is tested and
works. The portable C++ safety core passes its host tests. **No QNX target
execution, QNX IPC behavior, or physical actuator safety is verified**, and
no actuator driver exists in this repository. Do not connect it to physical
robot actuators.

## Evidence run during this audit

| Area | Command / environment | Result |
| --- | --- | --- |
| Python tests | `.venv\Scripts\python.exe -m pytest -q` (3.12.10) | **55 passed** (1 non-failing StarletteDeprecationWarning) |
| Python lint | `python -m ruff check .` | Passed |
| Python coverage | `pytest --cov=ai --cov=backend --cov=simulation` | 87% total (1676 stmts); `routes.py` 78%, `qnx_gateway.py` 84%, `config.py` 79% |
| Fresh install | New venv from `requirements.txt` only, then `pytest -q` | Install OK; **55 passed** (missing-package check) |
| Dashboard | `npm run build` (Node 26.15.0) = `tsc -b && vite build` | Passed; 2202 modules transformed |
| Portable C++ tests | WSL2 Ubuntu, g++ 15.2.0, `make host-test` | Exit 0 (assert harness, no failures) |
| C++ simulator | `make host-simulator` | Exit 0; 8 steps, `state=0` (NORMAL) throughout |
| C++ benchmark | `make host-benchmark` (-O2) | Exit 0; message-processing p50/p95/p99 ≈ 2.8/3.3/4.3 µs; 10,000/10,000 over-limit commands rejected; watchdog detected at 2000.005 ms (configured 2000 ms). Host-only numbers, **not** QNX WCET |
| C++ sanitizers | g++ `-fsanitize=address,undefined`, full core test harness | Exit 0, no sanitizer reports (test-helper `strncpy` truncation warnings only) |
| QNX build gate | `make qnx` in WSL, no SDP config | Refuses to build: “Set QNX_VARIANT, QNX_VARIANT_OPTION, and QNX_CXXFLAGS…” (`qnx/Makefile:25-31`); `q++`/`qcc`/QEMU not found; `QNX_HOST`/`QNX_TARGET` unset |
| mypy | `python -m mypy` in project venv | **Not verified**: venv `internal` DLL load blocked by machine Application Control policy |

Pre-existing browser smoke evidence in `.playwright-mcp/` (2026-12-13) was
not re-run in this audit; the dashboard production build above was.

## Findings (prioritized)

### F-01 — HIGH — FIXED: generic fault recovery silently cleared the E-stop latch (C++)
`SafetyStateMachine::Recover()` accepted any authorized recovery from `Stop`
— which includes the E-stop state — and cleared `emergency_stop_latched_`.
The old C++ tests explicitly asserted this (`Recover(true,true)` after
`LatchEmergencyStop()` → `Normal`, `CanMove()`). A recovery process intending
a fault reset would therefore silently re-enable movement after an emergency
stop. The Python mock already refused this (`mock_supervisor.py:48-61`,
`request_recovery` only from `DEGRADED`/`FAULT`).

Fix applied at the source, preserving the legitimate explicit path:

- `Recover()` now refuses while `emergency_stop_latched_` is set
  (`qnx/safetyd/state_machine.cpp`).
- New distinct message type `EmergencyStopReset` (`qnx/common/messages.h`),
  validated like recovery (zero motion, identity, freshness/expiry), handled
  by a new supervisor branch calling `ResetEmergencyStop()` only when an
  E-stop is actually latched (`qnx/safetyd/supervisor.cpp`).
- `ipc_server.cpp` gates both `Recovery` and `EmergencyStopReset` to the
  separately configured trusted recovery PID; the TCP gateway still forwards
  only `proposal`/`emergency_stop` (`qnx/gateway/tcp_server.cpp:124-126`), so
  no network/AI client can send either reset type.
- Tests updated and extended: generic recovery after E-stop is denied with
  `EmergencyStopLatched`; unauthorized E-stop reset denied; authorized
  explicit reset succeeds and motion resumes only after fresh heartbeat.
  `make host-test`, `host-simulator`, `host-benchmark`, and the ASan/UBSan
  harness all pass after the fix. `docs/safety-model.md` updated.

### F-02 — MEDIUM — FIXED: velocity configuration could exceed protocol/C++ caps
`Settings` accepted `max_linear_mps > 1.0` / `max_angular_rps > 1.5`, above
the protocol-v1 and C++ hard limits (`ai/protocol.py`, `ProposalInput`,
`qnx/common/config.h`), so mock approvals could diverge from target behavior.
`Settings.__post_init__` now rejects limits above 1.0 m/s / 1.5 rad/s, with
tests (`tests/unit/test_safety.py`). Full suite: 55 passed after the fix.

### F-03 — HIGH (deployment) — REMAINING: unauthenticated control plane
FastAPI exposes proposal/E-stop/reset/scenario endpoints with no
authentication, and the QNX TCP gateway binds `INADDR_ANY`
(`qnx/gateway/tcp_server.cpp:42`) with a plaintext, unauthenticated protocol.
Safety validation still applies to every proposal, and E-stop is the safe
direction, but any reachable peer can inject in-envelope proposals or force
stops (denial of service), and in mock mode reset a `FAULT` latch.
Mitigation until protocol v2 adds authentication: bind host services to
loopback only (as the docs prescribe), put the gateway on a dedicated,
firewalled link, and never expose either interface to untrusted networks.
Not fixed in code here because authentication changes the wire protocol
(requires protocol versioning, credential provisioning, and dashboard
changes) — recorded as the top remaining item.

### F-04 — MEDIUM — REMAINING: supervisor-reported state is dropped in QNX mode
`IpcResponse.state` exists in C++ but the JSON decision frame carries no
state field, and Python sets `_reported_state = "UNKNOWN"` after every
exchange (`qnx_gateway.py:307`). In QNX mode `/api/safety/state` and the
dashboard therefore never show NORMAL/CAUTION/STOP/FAULT. Fail-closed
behavior is unaffected (approvals are still validated and correlated), but
operator situational awareness is missing. Fix requires a protocol-v2
decision field (additive optional `state` in v1 is possible, but the
gateway’s malformed-frame path has no trustworthy state to report, so this
needs a deliberate design, not a formatter tweak).

### F-05 — MEDIUM — REMAINING: PID-based trust for health/recovery sources
`safetyd` trusts health and recovery IPC senders by numeric PID from
environment variables (`qnx/safetyd/main.cpp`, `ipc_server.cpp`). PID reuse
after a trusted process exits, and any local process that can guess/obtain
the configured PID assignment, are not addressed (no credential/uid check).
Not verifiable without the QNX target; evaluate QNX `procmgr` credential
APIs during SDP integration.

### F-06 — MEDIUM (by-design divergence) — host mock ≠ target core
Documented in `docs/safety-model.md:64-68` and confirmed by inspection: the
mock has no acceleration limits or CAUTION state, latches `DEGRADED` instead
of `STOP`, auto-recovers `DEGRADED→READY` on heartbeat when sensors are
fresh, and does not latch `STOP` on unsafe-clearance rejection. Mock test
success must not be read as target decision parity.

### F-07 — LOW — REMAINING: dependency warning and unpinned resolution
`StarletteDeprecationWarning` (httpx-based `TestClient`; upstream recommends
`httpx2`). Python requirements are ranges without a lockfile, so fresh
installs resolve to newest allowed versions (verified working today, see
evidence table); pin or lock before any safety-relevant deployment.

### F-08 — LOW — REMAINING: gateway heartbeat proves less than it appears to
Python heartbeats terminate at the gateway’s ping handler
(`tcp_server.cpp:115-123`), not at `safetyd`. `connection_status.connected`
can therefore be true while `safetyd` is dead; exchanges then fail closed
with 503, so this is a diagnosability issue, not a safety bypass.

## Evaluation by area

| # | Area | Status | Basis |
| --- | --- | --- | --- |
| 1 | Architecture quality | **Partially verified** | Clean layering (agents → orchestrator → transport → supervisor → world/test double); authority boundaries explicit in code and docs. Weaknesses F-03/F-04. No CI, no Docker. |
| 2 | AI / safety separation | **Verified (host + portable core)** | AI returns proposals only (`ai/`, no actuator imports — verified by import audit). All motion paths go through `transport.submit()`; `SimulationWorld.step` independently requires a matching approved decision (probe: rejected authorization → `PermissionError`, robot unmoved). TCP gateway forwards only proposals/E-stops; recovery/health are local-IPC-only and PID-gated. |
| 3 | QNX native IPC | **Not verified** | `MsgReceive`/`MsgSend`/`name_attach` code (`ipc_server.cpp`, `ipc_client.cpp`) has never compiled or run here: no SDP, no `q++`; `make qnx` gate correctly refuses without SDP-derived config. Portable core behind the IPC boundary is host-tested. |
| 4 | Real-time design | **Partially verified** | Bounded work everywhere (frame/message caps, 250 ms read/IPC timeouts, separate SCHED_FIFO E-stop listener thread at priority 20 vs 10, µs-scale host validation). No WCET/scheduling analysis; safetyd is single-threaded so E-stop IPC can queue behind one in-flight message (bounded, unmeasured on target). |
| 5 | Thread safety | **Partially verified** | Python: single event loop; agents run via `asyncio.to_thread` and are stateless; sequence assignment and transport sequence guard are synchronous sections; event queues are asyncio-only. C++: safetyd single-threaded receive loop; gateway threads share no mutable state (per-call `coid`). No concurrent-load tests exist. |
| 6 | Memory safety | **Partially verified** | Fixed-size buffers, parser/formatter bounds checks, exact-length IPC check before `memcpy`, hex/NUL validation of request IDs before `%s` formatting, sanitizer harness clean. `IpcRequest`/`IpcResponse` are plain structs sent over native IPC — ABI/layout and QNX `MsgReceive` truncation semantics are target-unverified. |
| 7 | Input validation | **Verified (host + portable core)** | Strict pydantic (`extra=forbid`, finite checks, ID pattern, expiry ordering), strict hand-written JSON parser (duplicate/unknown fields, overflow-checked integers, finite doubles), velocity/acceleration/clearance/freshness/sequence/replay checks in both supervisors; malformed input is rejected, never clamped. |
| 8 | Fault handling | **Verified (host + portable core), after F-01 fix** | Watchdogs latch STOP/FAULT and are not cleared by heartbeats; clock failure → FAULT; transport errors → 503 + fault event, never approval; agent exceptions/timeouts → logged safe-stop proposals (no empty handlers on safety paths; the only `pass` handlers are socket-close cleanup). E-stop latch now survives generic recovery (F-01). Physical safe-stop behavior: no actuator driver exists — **not verified**. |
| 9 | Network security | **Not verified / insufficient for deployment** | F-03, F-05, F-08. CORS is restricted to localhost:5173 and docs bind loopback, but there is no authentication or TLS on any interface. |
| 10 | Testing coverage | **Partially verified** | 55 Python tests pass (87% line coverage; scenario route handlers and several gateway/config error branches uncovered); assert-based C++ harness passes incl. ASan/UBSan; dashboard has **no unit tests** (typecheck+production build only; browser smoke pre-existing, not re-run). No target/QEMU tests, no load/concurrency tests, no coverage for `ipc_server.cpp`/`tcp_server.cpp`/`ipc_client.cpp` (QNX headers). |
| 11 | Performance | **Partially verified** | Host benchmark: framed-message processing p50 ≈ 2.8 µs, watchdog detection 2000.005 ms vs 2000 ms configured, 10,000/10,000 unsafe commands rejected. Excludes TCP, IPC, scheduling, actuators — not a real-time guarantee. |
| 12 | Documentation | **Verified** | Architecture, protocol, API, safety model, testing, and fault reports exist and match code where checked (one divergence found and fixed: F-01 vs safety-model invariants; `docs/safety-model.md` updated). This report is the audit record. |
| 13 | Deployment reproducibility | **Partially verified** | Fresh venv built only from `requirements.txt` passes all 55 tests; `package-lock.json` present and dashboard builds. No CI, no Docker, Python deps unpinned (F-07), setup scripts accept any Python ≥3.11 (this machine’s default 3.15 was deliberately not used; venv is 3.12.10). QNX build is reproducibility-gated on operator-supplied SDP flags by design. |

## AI-bypass summary (verified chain)

1. AI agents emit `AgentCommand` proposals only; orchestrator validates
   producer identity, sequence, robot ID, and tick timestamp, and converts
   failures/timeouts into explicit zero-motion proposals.
2. FastAPI converts proposals to fresh-sequenced `ProposalCommand`s and calls
   the configured transport; rejections and transport errors never move the
   robot (503 + fault event on QNX exchange failure).
3. The world independently refuses `step()` without a matching approved
   decision (request ID + sequence).
4. On the target path, the gateway forwards only proposals/E-stops to
   `safetyd` over native IPC; health telemetry and recovery come only from
   separately trusted local PIDs; the host cannot send them at all.

## E-stop recovery summary (after F-01)

- Heartbeats/watchdog expiry can never clear an E-stop latch (tested Python
  and C++).
- Generic `Recovery` now refunds `EmergencyStopLatched` and leaves the
  system in `STOP` (tested: state machine, supervisor, validator).
- Only explicit `EmergencyStopReset` from the trusted recovery PID, with
  fresh sensor data, live watchdogs, and adequate clearance, clears it —
  then motion still requires a new, in-envelope proposal.
- Python mock has no E-stop reset at all (fail-closed divergence, F-06).

## Remaining issues (priority order)

1. **F-03** Authenticate/encrypt all control interfaces before any
   non-loopback deployment; until then loopback + dedicated link only.
2. **QNX verification**: build with the actual SDP 8.0 toolchain, run target
   tests listed in `docs/testing.md` (IPC semantics, priority under load,
   clock/watchdog behavior), then QEMU, then hardware.
3. **F-04** Protocol-v2 supervisor state reporting to host/dashboard.
4. **F-05** Replace/augment PID trust with QNX credential checks.
5. **F-06** Decide whether mock/target parity (acceleration, CAUTION,
   latching policy) should be closed or formally accepted per-deployment.
6. **Untested**: `ipc_server.cpp`/`tcp_server.cpp`/`ipc_client.cpp` (no QNX
   headers here), dashboard component behavior (no frontend tests), Python
   scenario-route handlers (`routes.py:472-617` largely uncovered),
   concurrent-request behavior, mypy (environment-blocked).
7. **F-07/F-08** Dependency pinning/httpx2 migration; heartbeat semantics.

## QNX verification status

**Not verified.** No QNX SDP 8.0, `q++`, QEMU, or target was available in
this environment (`docs/testing.md` agrees). The Makefile gate was verified
to refuse an unconfigured build. All QNX-specific sources are
**partially verified at the portable-logic level only** and must be compiled
and exercised with the real toolchain before any claim is made.
