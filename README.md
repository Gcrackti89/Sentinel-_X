# SentinelX

[![CI](https://github.com/Gcrackti89/Sentinel-_X/actions/workflows/ci.yml/badge.svg)](https://github.com/Gcrackti89/Sentinel-_X/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**Autonomous AI Safety Supervisor for Real-Time Robotics**

SentinelX separates *movement proposals* from *safety approval*. AI agents
never command actuators directly: they emit bounded velocity proposals, and
an independent safety supervisor decides — approve or reject — before anything
moves. On the host, a simulator advances only when it receives a matching
approved decision. On the intended target, a portable C++ safety core running
under QNX `safetyd` makes the same decision behind native IPC.

SentinelX is an **engineering prototype, not a safety-certified controller**.
Do not connect it to physical robot actuators. Host simulation results are
never evidence of QNX compatibility or physical safety.

## Why proposal/approval separation?

- AI components fail in creative ways (stale perception, bad timestamps,
  out-of-envelope speeds). A separate, simpler validator can bound the damage:
  every proposal is checked for freshness, sequence, velocity envelope,
  sensor freshness, and stopping clearance before motion is allowed.
- Emergency-stop latching is independent of AI health: heartbeats and generic
  recovery can never clear an E-stop; only an explicit, authorized reset can,
  and recovery can never be issued by the gateway/AI path at all.
- The decision boundary is testable: the Python host mock, the portable C++
  core, and (eventually) the QNX target share a protocol, so host tests can
  probe supervisor semantics without pretending to be target evidence.

## Architecture

```mermaid
flowchart TD
    subgraph AI["AI agents (proposal-only)"]
        A1[Perception] --> A2[Navigation]
        A2 --> A3[Risk]
        A3 --> A4[Recovery]
    end
    A4 -->|AgentCommand: movement proposal| ORCH[Orchestrator<br/>sequence / identity checks]
    ORCH -->|fresh ProposalCommand| TR{Transport}
    TR -->|SENTINELX_TRANSPORT=mock| MOCK[Host mock supervisor<br/>dev double ONLY]
    TR -->|SENTINELX_TRANSPORT=qnx| GW[QNX TCP gateway<br/>plaintext, unauthenticated today]
    GW -->|native IPC| SD[safetyd<br/>portable C++ core]
    MOCK -->|Decision: approved / rejected + state| DEC
    SD -->|validated decision only| DEC{Decision gate}
    DEC -->|approved, matching id+sequence| SIM[Simulation world /<br/>future verified target]
    DEC -->|rejected or transport error| STOP[No motion<br/>fault event, 503 on transport failure]
    SIM --> TEL[Telemetry: REST + WebSocket]
    TEL --> DASH[React dashboard]
```

Host mock and QNX target intentionally differ (acceleration limits, CAUTION,
stop latching, startup state). See the divergence matrix in
[docs/safety-model.md](docs/safety-model.md). Mock approvals must never be
used to predict target decisions.

## Features (implemented)

- Deterministic proposal-only AI agents with timeouts and safe-stop fallbacks.
- Independent validation: velocity envelope, command age/expiry, clock skew,
  duplicate request IDs, sequence replay, sensor freshness, stopping-distance
  clearance.
- Latched emergency-stop with priority path; generic recovery cannot clear it.
- Watchdogs (sensor + agent-proposal on target core); expiry latches a fault
  state requiring explicit recovery.
- Host simulation: NumPy differential-drive world with 10 fault-injection
  scenarios (stale sensor, watchdog timeout, duplicate replay, excessive
  velocity, E-stop, recovery, …).
- Portable C++17 safety core (validator, state machine, supervisor, watchdog,
  protocol parser, unicycle simulator) with host tests and benchmark.
- React/TypeScript dashboard: state, robot map, safety panel, agent status,
  metrics, scenario runner (host mock only).
- REST + WebSocket APIs; optional control-plane token auth (constant-time
  compare, timestamp window, single-use nonce) for mutating endpoints.
- Supervisor state in decision frames (`NORMAL/CAUTION/STOP/FAULT`), and
  gateway-vs-safetyd liveness reported separately.

## Verification status

| Component | Status |
|---|---|
| Host Python vertical slice (agents → mock supervisor → simulator → dashboard API) | VERIFIED — 66 tests pass (see below) |
| Portable C++ safety core on host (g++ -std=c++17, incl. sanitizers) | VERIFIED on host |
| Dashboard production build (typecheck + Vite) | VERIFIED on host; **no frontend unit tests exist** |
| QNX SDP 8.0 build, native IPC execution, QEMU, scheduling/latency | **NOT VERIFIED — BLOCKED** (no SDP in dev environment) |
| Authenticated/encrypted host↔QNX transport | NOT IMPLEMENTED (gateway is plaintext; use a dedicated firewalled link) |
| Target telemetry producer, recovery service, actuator driver, physical E-stop | NOT IMPLEMENTED |
| Safety certification | NOT CLAIMED |

Full evidence: [docs/testing.md](docs/testing.md),
[docs/audit-report-2026-12-13.md](docs/audit-report-2026-12-13.md),
[docs/OPEN_SOURCE_AUDIT.md](docs/OPEN_SOURCE_AUDIT.md).
QNX target work is tracked in [docs/QNX_TARGET_VALIDATION_PLAN.md](docs/QNX_TARGET_VALIDATION_PLAN.md).

## Development setup

Prerequisites: Python 3.11+ (3.12 recommended), Node.js 20+, and — for the
portable C++ host tests only — GNU Make with a C++17 compiler (tested under
WSL2 Ubuntu). Local resource use is intentionally small (no Docker, no
heavyweight services).

Windows (PowerShell):

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
$env:SENTINELX_TRANSPORT = "mock"
# Optional but recommended for any non-loopback exposure:
# $env:SENTINELX_CONTROL_TOKEN = "<random value, 16+ chars>"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Linux / WSL:

```bash
sh scripts/setup.sh
source .venv/bin/activate
export SENTINELX_TRANSPORT=mock
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Dashboard (second terminal):

```powershell
Set-Location dashboard
npm ci            # uses the committed package-lock.json
$env:VITE_SENTINELX_CONTROL_TOKEN = $env:SENTINELX_CONTROL_TOKEN  # if auth enabled
npm run dev
```

API docs: <http://127.0.0.1:8000/docs> · Dashboard: <http://127.0.0.1:5173>

Do not set `SENTINELX_TRANSPORT=qnx` until a real QNX gateway is built,
configured, and reachable. QNX mode never falls back to the mock.

## Tests

```powershell
# Python (from repo root, venv active)
python -m pytest -q
python -m ruff check .
python scripts/secret_scan.py --history

# Dashboard (dashboard/)
npm run build

# Portable C++ core (Linux/WSL; host compiler only, NOT a QNX build)
make -C qnx host-test
make -C qnx host-simulator
make -C qnx host-test-sanitized
```

See [docs/CONTRIBUTOR_TESTING_GUIDE.md](docs/CONTRIBUTOR_TESTING_GUIDE.md)
for what each command does and does not prove.

## Security notes

- Without `SENTINELX_CONTROL_TOKEN`, mutating API endpoints are
  unauthenticated: **bind to loopback only** and never expose the host API
  or the QNX gateway to untrusted networks.
- The host↔QNX gateway protocol is plaintext and unauthenticated today.
  Keep it on a dedicated, firewalled link pending a TLS 1.3 + mutual-auth
  design on target.
- Report vulnerabilities privately per [SECURITY.md](.github/SECURITY.md);
  never commit secrets (see [docs/SECRETS_AND_CONFIGURATION.md](docs/SECRETS_AND_CONFIGURATION.md)).

## Documentation

- [Architecture](docs/architecture.md) ·
  [Safety model](docs/safety-model.md) ·
  [Protocol spec](docs/protocol-spec.md)
- [REST/WebSocket API](docs/api.md) ·
  [Installation & configuration](docs/installation.md) ·
  [Secrets & configuration](docs/SECRETS_AND_CONFIGURATION.md)
- [Testing & benchmarks](docs/testing.md) ·
  [Fault injection](docs/fault-injection-report.md) ·
  [QNX integration](docs/qnx-integration.md) ·
  [QNX validation plan](docs/QNX_TARGET_VALIDATION_PLAN.md)
- [Engineering audits](docs/audit-report-2026-12-13.md) ·
  [Open-source audit](docs/OPEN_SOURCE_AUDIT.md) ·
  [Readiness report](docs/OPEN_SOURCE_READINESS_REPORT.md)
- [Maintainers guide](docs/MAINTAINERS_GUIDE.md) ·
  [Release checklist](docs/RELEASE_CHECKLIST.md)

## Community

SentinelX is MIT-licensed. Contributions are welcome — especially focused bug
fixes, tests, documentation, and carefully reviewed safety/security work.

- [Contributing](.github/CONTRIBUTING.md) ·
  [Code of Conduct](.github/CODE_OF_CONDUCT.md) ·
  [Security policy](.github/SECURITY.md)
- [Bug reports](.github/ISSUE_TEMPLATE/bug_report.md) ·
  [Feature requests](.github/ISSUE_TEMPLATE/feature_request.md)
- [Changelog](CHANGELOG.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) ·
  [MIT License](LICENSE)

Please read the safety model and testing docs before touching supervisor,
E-stop, recovery, transport, or QNX code — and always distinguish host
results from QNX target results.
