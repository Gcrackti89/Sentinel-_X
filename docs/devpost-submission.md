# Devpost Submission Draft

## Project title

**SentinelX — Proposal-Only AI with an Independent Robotics Safety Supervisor**

## Elevator pitch

SentinelX demonstrates a robotics architecture in which deterministic AI
agents can propose motion, but cannot authorize it. A host-only mock supervisor
validates proposals before the development simulation is allowed to move; a
separate portable C++ safety core is host-tested but has not been built on QNX.

## Project description

SentinelX is a development prototype for supervising autonomous robot
proposals. Its offline perception, navigation, risk, and recovery agents
operate on virtual LiDAR-like telemetry and produce bounded, versioned
movement proposals. FastAPI transports the proposals and broadcasts telemetry
and decisions to a React monitoring dashboard. A host-only mock supervisor
rejects invalid or unsafe commands; the simulator requires an explicit
approval matching the proposal ID and sequence before changing robot pose.

The repository also contains a portable C++17 safety core, bounded JSON
protocol parser, QNX-specific process/gateway source, host tests, and a
repeatable host benchmark. The current benchmark numbers characterize only
the portable host C++ core and are documented with their environment in
[`testing.md`](testing.md).

## What is innovative

* Separates agent-generated actions from safety authorization.
* Makes the simulation enforce the same proposal/approval correlation rule
  rather than trusting an AI result.
* Keeps host mock mode explicitly labeled and fails closed instead of silently
  substituting it when QNX transport is selected.
* Exercises stale, duplicate, malformed, excessive-speed, obstacle,
  watchdog, emergency-stop, and recovery cases with deterministic tests.
* Exposes decisions and telemetry as operator-visible events instead of
  presenting AI confidence as a safety guarantee.

## QNX integration and verification status

The project includes QNX-specific C++ source for `sentinel-safetyd`,
`sentinel-gateway`, native message passing through QNX named-service APIs, and
a bounded host-to-target TCP protocol. **The QNX source has not been built or
run on QNX SDP 8.0.** QNX SDP and `qemu-system-x86_64` were unavailable during
the audit. There is no QEMU boot, QNX terminal log, or target screenshot to
submit.

The QNX health/sensor producer, local recovery service, and actuator driver
are also not included. The host C++ test harness does not verify QNX IPC,
scheduling, target timing, or physical safety. Do not describe SentinelX as a
working QNX robot or safety-certified system.

## Technology stack

* Python 3.12.10 tested environment; FastAPI, Pydantic, asyncio, NumPy
* Deterministic multi-agent proposal pipeline
* C++17 portable safety core; GNU g++ 15.2.0 host testing in WSL2
* React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React
* REST, WebSocket, bounded newline-delimited JSON gateway protocol
* QNX SDP 8.0 and QEMU are intended target dependencies, not verified here

## Build and run

Host mock API, PowerShell terminal 1:

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\Activate.ps1
$env:SENTINELX_TRANSPORT = "mock"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Dashboard, PowerShell terminal 2:

```powershell
Set-Location dashboard
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`; API documentation is at
`http://127.0.0.1:8000/docs`. Run host checks from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

The portable C++ test and benchmark targets require WSL/Linux with GNU Make
and a C++17 compiler:

```sh
make -C qnx host-test host-simulator host-benchmark HOST_CXX=g++
```

## Demo video storyboard

Use the time-coded, host-mock-only script in [`demo-script.md`](demo-script.md).
The video should show the mock label, a rejected excessive-velocity proposal,
live host telemetry, and the latched development E-stop. End with a clear
slide listing QNX, QEMU, sensor-process, recovery-process, and actuator work as
unverified or incomplete. Do not show fabricated target output.

## Submission readiness

Ready as an honestly labeled **host prototype / architecture demonstration**.
Not ready for any claim that the system was built or executed on QNX, that it
controls a robot, or that its safety function is certified. If the event
requires a demonstrated QNX 8.0/QEMU integration, that requirement remains
unmet until a licensed SDK, supported image, and actual target run are
available.
