# Implementation Roadmap

Work proceeds in gated phases. A phase is not called complete until its
available tests pass and its documentation describes remaining limitations.

## Phase 0 — Architecture and safety contract

* Define trust boundaries, proposal-only AI behavior, QNX decision ownership,
  dependencies, wire framing, integration assumptions, and repository layout.
* **Gate:** review architecture, safety and protocol documents before target
  integration.

## Phase 1 — Host development vertical slice

* Implement schemas, deterministic agents, simulation, explicit mock safety
  supervisor, and FastAPI REST/WebSocket services.
* Add focused tests for bounds, duplicate/stale proposals, emergency-stop
  priority, event delivery, and API mode selection.
* Implement the operator dashboard against the host API.
* **Gate:** host unit/integration tests and frontend production build. Mock
  results are labeled as mock results.

## Phase 2 — QNX safety core and native IPC

* Implement fixed-size C++ command structures, validator, state machine,
  watchdog/fault handling, E-stop latch, and native QNX IPC endpoint.
* Build portable core tests on the host without claiming QNX coverage.
* **Gate:** QNX SDP 8.0 build and QNX-target unit tests in an authorized QNX
  environment.

## Phase 3 — QNX gateway and protocol integration

* Implement bounded TCP framing, protocol validation, translation to native
  IPC, reply mapping, connection timeout, and fail-closed behavior.
* Add malformed, oversized, delayed, disconnected, and duplicate-message
  integration tests.
* **Gate:** gateway/supervisor integration on QNX 8.0 with recorded build and
  test output.

## Phase 4 — QEMU and robot-target integration

* Select a compatible QNX 8.0 image/BSP and QEMU machine profile. Integrate
  target executor/driver and verified telemetry.
* Validate watchdog timing, E-stop behavior, clock integrity, and fault
  recovery under target scheduling/load.
* **Gate:** repeatable QEMU and hardware acceptance procedures; QEMU does not
  replace physical E-stop or hardware safety validation.

## Phase 5 — Hardening and release

* Complete threat model, transport security, resource budgets, performance
  characterization, hazard analysis, operator procedures, and release
  artifact provenance.
* **Gate:** safety/engineering review and target-specific evidence. No
  certification claim is made by this roadmap.

## Current status

The repository's Phase 0 documentation and Phase 1 host/API, agent, mock-only
simulation, transport, and dashboard code are implemented and tested. The
portable C++17 supervisor core, bounded protocol parser, and in-process
simulator compile and run in WSL host mode; this does not build the QNX
processes. QNX SDP 8.0, QEMU, target telemetry/recovery producers, and an
actuator driver are unavailable, so Phases 2–4 target gates remain open.
Phase 5 hardening, timing/WCET work, threat-model review, physical E-stop,
hazard analysis, and certification evidence remain incomplete. See the dated
host-only measurements and limitations in [testing.md](testing.md).
