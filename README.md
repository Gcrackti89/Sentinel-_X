# SentinelX

**Autonomous AI Safety Supervisor for Real-Time Robotics**

SentinelX is designed so AI agents submit movement proposals while an
independent QNX safety supervisor makes the final validation decision. The host
development mode includes an explicitly labeled mock supervisor; it is not
QNX and must not be used as evidence of QNX behavior.

## Verification status

The host development vertical slice is implemented and tested: deterministic
proposal-only agents, FastAPI REST/WebSocket services, a host-only mock
supervisor, a NumPy differential-drive simulator, and the React dashboard. The
portable C++ safety core and in-process simulator also compile and run under
WSL with GNU C++17. Test and host-benchmark results are recorded in
[docs/testing.md](docs/testing.md).

**QNX SDP 8.0, QEMU, native QNX IPC execution, target telemetry, a recovery
producer, and a robot actuator driver have not been verified or supplied.**
The QNX-specific sources are not represented as a working QNX deployment.
SentinelX is an engineering prototype, not a safety-certified controller; do
not connect it to physical robot actuators.

## Development setup

Requires Python 3.11+ and Node.js 20+. For the host mock API:

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
$env:SENTINELX_TRANSPORT = "mock"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

On Linux, run `sh scripts/setup.sh` and activate `.venv/bin/activate`.

API docs: <http://127.0.0.1:8000/docs>

The dashboard can be started in a second terminal:

```powershell
Set-Location dashboard
npm ci
npm run dev
```

Run host verification from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
Set-Location dashboard
npm run build
```

The portable C++ tests and benchmark require GNU Make and a C++17 compiler
(tested under WSL); see [docs/testing.md](docs/testing.md). Do not set
`SENTINELX_TRANSPORT=qnx` until an actual QNX 8.0 gateway is built, configured,
and reachable. QNX mode does not silently fall back to mock mode.

## Documentation

* [Architecture and dependencies](docs/architecture.md)
* [Implementation roadmap](docs/implementation-roadmap.md)
* [Safety model](docs/safety-model.md)
* [Agent and host-to-QNX protocols](docs/protocol-spec.md)
* [Backend REST and WebSocket API](docs/api.md)
* [Installation and environment configuration](docs/installation.md)
* [Test and benchmark report](docs/testing.md)
* [Engineering audit report (2026-12-13)](docs/audit-report-2026-12-13.md)
* [Independent engineering audit](docs/engineering-audit.md)
* [Fault-injection report](docs/fault-injection-report.md)
* [Demo video script](docs/demo-script.md)
* [Devpost submission draft](docs/devpost-submission.md)
* [MIT License](LICENSE)

## Community and contributing

SentinelX is open source under the MIT License. Contributions are welcome, especially focused bug fixes, tests, documentation improvements, and carefully reviewed safety/security enhancements.

* [Contributing guide](.github/CONTRIBUTING.md)
* [Code of Conduct](.github/CODE_OF_CONDUCT.md)
* [Security policy](.github/SECURITY.md)
* [Bug report](.github/ISSUE_TEMPLATE/bug_report.md)
* [Feature request](.github/ISSUE_TEMPLATE/feature_request.md)
* [Open-source readiness and release checklist](docs/OPEN_SOURCE_READINESS.md)

Please read the safety model and testing documentation before proposing changes to supervisor, emergency-stop, recovery, transport, QNX IPC, or actuator-related code. Host tests are not evidence of QNX target behavior or physical safety.
