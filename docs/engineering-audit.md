# SentinelX Engineering Audit

**Audit date:** 2026-12-13  
**Scope:** Repository source, host integration, portable C++ safety core,
network boundaries, tests, documentation, and build/deployment setup.  
**Disposition:** Host prototype only. Not approved for physical robot control.

## Executive assessment

The project has a sound high-level separation: deterministic AI components
produce proposals, the configured transport obtains a separate supervisor
decision, and the host simulator advances only on a matching approved decision.
The portable C++ core uses bounded messages and fixed buffers. Documentation
generally distinguishes host evidence from QNX claims.

The QNX implementation is not target-verified and is not a complete robot
safety system: there is no target sensor/health producer, actuator driver,
physical E-stop, or QNX recovery service. The TCP protocol is unauthenticated
and cleartext and the gateway binds all IPv4 interfaces. Do not expose it to an
untrusted network or connect it to physical actuators.

One high-priority host defect was fixed during this audit: proposal dispatch
previously refreshed the mock watchdog itself, and a late heartbeat could
clear `DEGRADED`. A new proposal could therefore erase evidence of a watchdog
timeout. Watchdog expiry now stays latched until explicit host recovery, direct
proposals do not refresh it, and active simulation ticks run a new agent cycle
instead of reusing the last velocity. The dashboard now exposes an explicit
host-only recovery control for `DEGRADED`/`FAULT`; it is unavailable in `E_STOP`.

## Prioritized findings

| Priority | Finding and evidence | Disposition |
|---|---|---|
| **P1 — deployment blocker** | `qnx/gateway/tcp_server.cpp` binds `INADDR_ANY` on proposal and E-stop ports. The protocol has no authentication or encryption. Any reachable client can submit proposals or repeatedly latch E-stop; a partial-frame client can occupy the single E-stop listener for its bounded read deadline. | Not patched: network identity, provisioning, and QNX validation are absent. Isolate the target behind a restrictive network/host firewall and add an approved authenticated transport before deployment. |
| **P1 — incomplete safety system** | QNX target telemetry, actuator output, physical E-stop wiring, and recovery producer are absent. An approval response is not connected to a target actuator. | Not implemented. Physical safety and end-to-end stopping cannot be claimed. |
| **P1 — requested IPC API not met** | `qnx/safetyd/ipc_server.cpp` and `qnx/gateway/ipc_client.cpp` use `name_attach`/`name_open` with `MsgReceive`/`MsgReply`/`MsgSend`; they do not call the specifically requested `ChannelCreate`/`ConnectAttach`. | Documented rather than silently represented as equivalent. Confirm API choice against SDP 8.0 docs and implement/build the required direct channel path if that requirement remains. |
| **P1 — watchdog bypass in host mock (fixed)** | `_dispatch_command` refreshed the heartbeat before validation, and `heartbeat()` could turn `DEGRADED` back into `READY`. This allowed a new proposal to mask an expired watchdog. | Fixed in `backend/app/services/mock_supervisor.py` and `backend/app/api/routes.py`; regression tests prove proposals cannot refresh an expired watchdog and heartbeat alone cannot recover it. Explicit reset is required. |
| **P1 — QNX build and runtime unverified** | `qcc`, `q++`, and `qemu-system-x86_64` are unavailable. `make qnx` stopped at its required target-configuration gate. No QNX target binary, QEMU boot, IPC, priority, or timing evidence exists. | Not verified. Host C++ results do not substitute for target verification. |
| **P2 — mock/target decision mismatch** | The Python mock does not implement target acceleration limits or `CAUTION`, and does not latch every unsafe-clearance rejection like the C++ core. | Documented limitation in `docs/safety-model.md` and `docs/testing.md`. Do not use mock approvals to predict target decisions. |
| **P2 — recovery identity is weak** | QNX recovery/health trust is based on configured PIDs (`SENTINELX_RECOVERY_PID` and `SENTINELX_HEALTH_PID`). PID reuse or a compromised trusted process defeats that assumption; service/channel access controls are not target-verified. | Deployment must protect process launch and identity. Use a stronger target-supported authorization policy where required. |
| **P2 — API has no caller authentication** | REST and WebSocket routes do not authenticate callers. CORS only constrains browser cross-origin access; it does not protect direct clients. The documented local Uvicorn command binds loopback by default, but exposed deployments are not protected. | Keep host development bound to loopback. Add authentication, authorization, and rate limits before exposing the API beyond a trusted local environment. |
| **P2 — shared host state concurrency is not stress-tested** | The API shares mutable simulation, safety, event, and orchestration objects. Some routes await agent execution while scenario/reset routes can mutate the same world. No concurrent scenario/proposal stress test or global operation lock is present. | No race was reproduced in this audit. Add serialization or a state owner/actor and test concurrent control requests before relying on host state under load. |
| **P2 — deployment is only partly reproducible** | Frontend has a package lock, but Python requirements are version ranges rather than a lock. No `docker-compose.yml` is present. Setup scripts provision Python packages but do not provision Node.js or QNX. | Pin/lock deployment dependencies and document external toolchain installation if reproducible release builds are required. |
| **P2 — E-stop replay semantics** | The C++ E-stop validator validates structure but does not reject duplicate or lower sequence numbers; an old valid E-stop can re-latch after a reset. This is fail-safe with respect to movement, but does not satisfy strict duplicate/stale rejection semantics. | Review the intended E-stop replay policy. Any change must preserve E-stop priority and be tested on target. |

## Assessment by requested area

| Area | Status | Assessment |
|---|---|---|
| Architecture quality | **Partially verified** | Components are separated by responsibility and transport selection fails closed; target actuator and telemetry integrations are missing. |
| AI/safety separation | **Partially verified** | Host agent/orchestrator code emits proposals, the API dispatches them through the selected supervisor, and the simulator requires matching approval. QNX mode has no mock fallback. This proves the exercised host call path, not resistance to arbitrary code executing inside the Python process or a target actuator path. |
| QNX native IPC | **Not verified** | Source uses QNX named-service wrappers and native message calls, but it is not compiled on QNX and does not use the requested direct `ChannelCreate`/`ConnectAttach` calls. |
| Real-time design | **Partially verified** | Fixed-size IPC structures, bounded TCP frames, monotonic clocks, a 100 ms watchdog receive timeout, and a higher-priority separate E-stop listener are present in source. QNX scheduling permissions, priority behavior, WCET, and end-to-end E-stop latency are unmeasured. |
| Thread safety | **Partially verified** | `safetyd` processes IPC serially; gateway normal/E-stop listeners are separate. Python has a sequence lock for agent ticks, but shared simulation/safety state has no common concurrency boundary and concurrent endpoint stress was not run. |
| Memory safety | **Partially verified** | Portable parser uses bounded input and fixed-size buffers; host C++ tests passed. No QNX compiler, sanitizer run, target memory/resource test, or long-duration soak test was performed. |
| Input validation | **Partially verified** | Host Pydantic schemas are strict and reject non-finite/out-of-range values. The portable parser checks required fields, duplicates, frame size, and finite numbers. QNX IPC sizes, target ABI, and API error semantics remain unverified. |
| Fault handling | **Partially verified** | Host E-stop latch/reset behavior and watchdog regressions passed. QNX source distinguishes recovery from E-stop reset and checks the configured recovery PID, but target execution and actuator response are unverified. |
| Network security | **Not verified / deployment blocker** | QNX TCP is unauthenticated, unencrypted, and bound to all IPv4 interfaces; API callers are unauthenticated. Local-loopback development is not a production security boundary. |
| Test coverage | **Partially verified** | 55 Python tests and the portable C++ safety harness passed. No QNX IPC tests, adversarial network tests, concurrent control stress tests, sanitizer tests, or physical fault-injection tests exist. |
| Performance | **Partially verified** | `docs/testing.md` records one 10,000-iteration host C++ run. It excludes QNX IPC, scheduling, TCP, and actuators; there are no target p50/p95/p99 or WCET results. |
| Documentation | **Partially verified** | Architecture, safety, protocol, API, installation, and test docs describe major target gaps. The watchdog behavior and per-tick proposal description were updated during this audit. Documentation cannot verify target behavior. |
| Deployment reproducibility | **Partially verified** | Windows/Linux host setup scripts and frontend lockfile exist. Python packages are not locked; no compose file or QNX image/BSP/build environment is supplied. |

## Emergency-stop and recovery invariant

Verified in host code and regression tests:

1. E-stop sets the mock state to `E_STOP`; heartbeat does not clear it.
2. The normal safety-reset endpoint rejects the active E-stop latch.
3. QNX source `SafetyStateMachine::Recover` refuses recovery while the
   emergency-stop latch is set; clearing it requires the distinct reset request
   and local recovery authorization.
4. AI recovery output is a movement proposal, not a reset authorization.
5. Simulation motion requires an approval matching the proposal ID and
   sequence.

Items 3–4 are source inspection only, not QNX runtime verification. There is no
physical E-stop or actuator integration to test.

## Verification performed

* Python suite: **55 passed**, one non-failing Starlette/httpx deprecation
  warning.
* Ruff: passed; `pip check`: no broken requirements.
* Dashboard TypeScript/Vite production build: passed.
* Portable C++17 safety harness under WSL/GNU g++: passed.
* Browser check: Safety Center displayed the recovery control in `DEGRADED`
  and required an explicit browser confirmation. It is not shown for `E_STOP`
  by component logic; the API regression test verifies E-stop reset rejection.
* QNX compiler and QEMU checks: unavailable. The QNX Makefile refused to build
  without SDP-derived variant/compiler configuration. No target result is
  claimed.
* Performance: one 10,000-iteration portable-core host run measured command
  validation p50/p95/p99 of 1.182/2.004/2.164 microseconds and framed
  processing p50/p95/p99 of 1.783/3.016/3.807 microseconds. The complete
  resource and watchdog results are in [`testing.md`](testing.md); none are
  QNX measurements.

## Required before any target deployment

1. Select and verify the SDP 8.0 IPC API and build every QNX process with the
   installed SDK.
2. Provide trusted target sensor/health and recovery services with robust
   identity and lifecycle controls.
3. Implement an actuator interface that consumes only supervisor-approved
   output, with measured braking response and independent physical E-stop.
4. Authenticate and isolate the host-to-QNX protocol; protect API and WebSocket
   access; test malformed traffic and E-stop listener availability.
5. Run QEMU and target tests under load, then hardware-in-loop fault and timing
   tests; record actual latency distributions and safe-state behavior.
6. Lock host dependencies and define a reproducible release/deployment
   environment.
