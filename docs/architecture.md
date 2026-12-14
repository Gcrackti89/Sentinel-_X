# SentinelX Architecture

## Purpose and safety boundary

SentinelX separates action generation from movement authorization. The Python
agents and dashboard are untrusted proposal sources. They can request a
bounded velocity command, but cannot approve it or access a motor interface.
The intended QNX safety supervisor is the sole authority that validates target
commands. A QNX actuator executor/driver is not implemented, so this repository
does not currently control a QNX-side robot. The supervisor decision path is
designed to be independent of AI, FastAPI, and cloud services.

The host `mock` transport is a development aid, not a Linux implementation of
the QNX supervisor and not evidence of QNX behavior. It has a separate,
explicit class and startup setting. Selecting QNX mode must fail closed if the
QNX gateway is unavailable; it must never fall back to mock mode.

## Components and trust zones

```text
 UNTRUSTED HOST (Python 3.11+, React)            QNX 8.0 TARGET
 ┌─────────────────────────────┐        bounded TCP protocol
 │ Dashboard ──REST/WebSocket──┼──────► ┌──────────────────────┐
 │ FastAPI / event service      │        │ TCP gateway process  │
 │ AI orchestrator              │        └──────────┬───────────┘
 │  perception/navigation/risk  │          QNX native MsgSend
 │  recovery                    │                  │
 │ robot simulation             │        ┌─────────▼────────────┐
 └──────────────┬──────────────┘        │ Safety supervisor     │
                │                       │ validator/state/watchdog│
                └── mock transport ───► │ fault manager / E-stop │
                 (development only)     └─────────┬────────────┘
                                                   │ future approved output
                                                   ┌─────────▼────────────┐
                                                   │ Not implemented:     │
                                                   │ executor / driver    │
                                                   └──────────────────────┘
```

### Host services

* **FastAPI** exposes health, telemetry, events, proposal submission, emergency
  stop, and WebSocket updates. Only movement proposals enter the gateway.
* **AI orchestrator** sequences perception, navigation, risk, and recovery
  agents. It returns a proposal; risk scores and agent consensus are advisory,
  never authorization.
* **Simulation** owns a virtual robot and sensor/obstacle state. It is not
  coupled to QNX target processes.
* **Transport selection** is explicit (`SENTINELX_TRANSPORT=mock|qnx`). The
  mock supervisor exists only in mock mode. QNX mode uses the host-to-QNX
  gateway protocol and reports connectivity failures. It does not expose host
  simulation telemetry or run telemetry-dependent AI ticks.
* **Dashboard** is an operator view and proposal client. It cannot bypass the
  safety supervisor.

### QNX processes

* **Safety supervisor source** contains the state machine, validation,
  sequence tracking, watchdog, fault handling, and emergency-stop latch.
  Target build and execution are unverified; no driver-facing command is
  emitted by the current repository.
* **QNX gateway** terminates the bounded TCP protocol and forwards decoded,
  fixed-size messages using QNX native message passing. The gateway is not a
  second safety authority.
* **Robot executor** accepts only supervisor-approved commands. Its device
  driver and physical E-stop wiring are deployment-specific and are not
  provided by the host mock.

## Command lifecycle

1. Sensors/telemetry are read by perception. Navigation creates a candidate
   velocity; risk and recovery can adjust or stop the proposal.
2. FastAPI assigns an increasing proposal sequence, a unique request ID, and
   an absolute UTC expiry. It submits the bounded proposal to the configured
   gateway.
3. The QNX gateway validates framing and fields, then sends a fixed-size
   message to the supervisor using native IPC.
4. A trusted QNX-local sensor/health process sends bounded native IPC telemetry.
   The QNX supervisor checks sensor freshness and stopping clearance, command
   bounds/freshness, sequence uniqueness/order, and faults. Only a valid command
   in the operational state can be approved.
5. The supervisor replies with an explicit approval/rejection and reason.
   The host records and broadcasts that decision. A target actuator executor
   that consumes approved commands is a missing integration.
6. Emergency stop uses a distinct high-priority message path and latches the
   supervisor into the emergency-stopped state. Clearing it requires an
   explicit reset operation under the target's reset policy; normal movement
   cannot clear the latch.

The host API and simulation do not constitute a safety-rated control loop.
Network timing, clock integrity, physical braking, actuator feedback, and
hazard analysis require target-specific verification.

## Dependency graph

```text
Dashboard ──HTTP/WebSocket──► FastAPI API ──► event/telemetry services
                                  │
                                  ├──► AI orchestrator ──► four agents
                                  │                         │
                                  │                         └─► proposal only
                                  ├──► simulation (mock/dev)
                                  └──► transport interface
                                         ├── mock supervisor (mock only)
                                         └── QNX TCP client → QNX gateway
                                                               │
                                           QNX gateway ──MsgSend/Receive──►
                                           QNX safety supervisor
                                             ├─ validator
                                             ├─ state machine
                                             ├─ watchdog/fault manager
                                             └─ approved output → executor
```

Dependencies point inward from interfaces: agents depend on telemetry and
command schemas, not on QNX internals; the API depends on the transport
interface, not on a specific validator; the QNX supervisor has no Python, AI,
dashboard, or cloud dependency.

Python runtime packages are maintained in `backend/requirements.txt`; the
root `requirements.txt` includes those plus test/lint tools. QNX SDP, QEMU,
and C++ target libraries are never Python dependencies. Host safety-envelope
environment values configure the mock only; target defaults are separate
compile-time constants in `qnx/common/config.h` and require deliberate,
reviewed synchronization.

## Repository structure

```text
backend/app/       FastAPI app, routes, schemas, services, config
ai/                deterministic agents and proposal orchestration
simulation/        virtual robot, sensors, obstacle model and scenarios
qnx/common/        bounded wire/IPC message definitions and target config
qnx/safetyd/       QNX-native supervisor, validator, state, watchdog, IPC
qnx/gateway/       QNX TCP gateway and native-IPC client
qnx/tests/         host-buildable safety-core tests and QNX-target tests
dashboard/         React/TypeScript operator dashboard
docs/              architecture, safety, protocol, install and test guides
tests/             host unit, integration, fault-injection and performance
scripts/           Windows/POSIX setup and run helpers
```

## QNX integration strategy

1. Keep safety decisions in a small C++17 supervisor core with fixed-size
   structures, bounded parsing, no dynamic allocation in the validation path,
   explicit timeouts, and deterministic rejection reasons.
2. Run the supervisor and gateway as distinct QNX processes. The supervisor
   registers a QNX `name_attach` channel and uses `MsgReceive`/`MsgReply`; the
   gateway uses `name_open`/`MsgSend`. It never authorizes or forwards around
   the supervisor.
3. Use a bounded newline-delimited UTF-8 JSON host protocol at the TCP boundary.
   The gateway validates frame length and schema before translating into the
   fixed-size IPC message. No unbounded input is copied into safety-process
   memory.
4. Use QNX SDP 8.0 `qcc`/`q++` and target headers/libraries for target builds.
   Host compilation can exercise only portable safety-core code and is not a
   QNX build or certification result.
5. Run on QEMU only after selecting a supported QNX image, machine profile,
   BSP, and licensed toolchain. A generic host or Linux process is not presented
   as QNX/QEMU.

The repository does not include QNX SDP, a QNX image/BSP, trusted sensor and
recovery producers, an actuator driver, or an executable QNX target. Those are
external prerequisites; target-specific APIs and timing must be verified on
the actual QNX 8.0 toolchain and target.

## Known assumptions and risks

* A QNX target has a trusted real-time clock with a configured maximum clock
  error. The supervisor rejects commands when clock validity cannot be
  established; deployments must provision and monitor clock synchronization.
* Network-level authentication/encryption and key provisioning are deployment
  responsibilities until a target threat model selects a concrete mechanism.
  The protocol alone is not an authenticated channel.
* A software emergency-stop message is not a substitute for a physical,
  hardwired emergency stop or safety-rated drive.
* Velocity limits, watchdog deadlines, obstacle clearances, and reset policy
  are configuration values requiring robot-specific hazard analysis.
* The QNX-local sensor/health producer and a supervisor-approved actuator
  output driver are not implemented; until integrated, the QNX target core does
  not control or physically stop a robot.
* The initial implementation is a development prototype and is not safety
  certified.
