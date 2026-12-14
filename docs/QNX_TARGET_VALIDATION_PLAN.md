# QNX Target Validation Plan

Status: **BLOCKED — no QNX SDP 8.0 environment available in the development
host used for this pass.** Nothing in this document claims target results.
Host (portable C++) results must never be recorded here as QNX evidence.

Related: `docs/qnx-integration.md`, `docs/testing.md`,
`docs/audit-report-2026-12-13.md` (QNX section), `qnx/Makefile`.

## Required environment

| Item | Requirement | Notes |
|---|---|---|
| QNX SDP | 8.0 (exact service pack recorded at test time) | `QNX_HOST`/`QNX_TARGET` set from the installed SDP; record `q++ --version` output |
| Toolchain | `qcc`/`q++` from SDP | Variant flags come from SDP docs, never guessed |
| Target variant | e.g. `x86_64` gcc variant as shipped by SDP | Record `QNX_VARIANT`, `QNX_VARIANT_OPTION`, `QNX_CXXFLAGS` |
| QEMU (optional first step) | `qemu-system-x86_64` with SDP-provided image/BSP | Proves boot/IPC only — still not hardware evidence |
| Hardware (final) | Spare target board + isolated bench setup | **No physical actuator connected** until the safety case below passes |

Build gate (existing): `make -C qnx qnx` **refuses** to build unless
`QNX_VARIANT`, `QNX_VARIANT_OPTION`, and `QNX_CXXFLAGS` are set from the
installed SDP (`qnx/Makefile` `check-qnx-config`). Keep this gate.

## Build flags to record

- Compiler version, variant option, optimization level.
- `QNX_GATEWAY_LDFLAGS` if any (record value; do not invent).
- Link/runtime libraries actually linked (QNX Neutrino libc/libm, pthread).

## IPC API decision to confirm on target

Current sources use `name_attach`/`name_open` with `MsgReceive`/`MsgReply`/
`MsgSend` (`qnx/safetyd/ipc_server.cpp`, `qnx/gateway/ipc_client.cpp`). They
do **not** use `ChannelCreate`/`ConnectAttach`. Against the real SDP 8.0
docs, the maintainer must confirm which API the deployment requires and, if
`ChannelCreate`/`ConnectAttach` is required, implement that path as a
separate, reviewed change. Do not represent the two APIs as equivalent
without target evidence.

## Test matrix

Record every row with target evidence (log excerpt, timestamp, binary hash).
Mark `BLOCKED` when the environment is missing; never backfill from host runs.

| ID | Test | Required environment | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|---|---|
| QNX-BUILD-01 | `make -C qnx qnx` with SDP flags | SDP 8.0 host | `sentinel-safetyd`, `sentinel-gateway`, `sentinel-simulator` build clean with `-Wall -Wextra -Wpedantic` | — | BLOCKED | — |
| QNX-IPC-01 | Gateway forwards proposal to safetyd via native IPC | QEMU or target | Decision returned, request_id/sequence correlated, `state` field present (F-04 fix) | — | NOT VERIFIED | — |
| QNX-IPC-02 | Malformed/oversized IPC message (wrong `msglen`) | QEMU or target | Rejected before copy; safetyd stays alive | — | NOT VERIFIED | — |
| QNX-IPC-03 | Health/recovery from wrong PID | Target (two processes) | `unauthorized_health_source` / recovery denied | — | NOT VERIFIED | — |
| QNX-IPC-04 | PID reuse after trusted process exit | Target | Documented behavior; no silent trust | — | NOT VERIFIED | — |
| QNX-ESTOP-01 | E-stop priority under proposal load | Target, loaded | E-stop decision latency recorded (p50/p95/max), no starvation | — | NOT VERIFIED | — |
| QNX-ESTOP-02 | Generic recovery while E-stop latched | QEMU or target | `emergency_stop_latched`; motion stays blocked | — | NOT VERIFIED | — |
| QNX-ESTOP-03 | Explicit `EmergencyStopReset` (authorized PID only) | Target | Motion resumes only after fresh heartbeat + in-envelope proposal | — | NOT VERIFIED | — |
| QNX-WD-01 | Sensor watchdog expiry (2000 ms) | QEMU or target | STOP latched; measured detection time recorded | — | NOT VERIFIED | — |
| QNX-WD-02 | Agent watchdog expiry (no approved proposal) | QEMU or target | STOP latched with agent-timeout reason | — | NOT VERIFIED | — |
| QNX-HB-01 | Gateway ping with safetyd dead | Target host pair | Host reports gateway connected but `safetyd_valid=false` (F-08) | — | NOT VERIFIED | — |
| QNX-NET-01 | Authenticated transport (TLS 1.3 + mTLS) design | Target pair | Only mutually authenticated peers accepted; plaintext refused | — | NOT IMPLEMENTED | — |
| QNX-SCHED-01 | `SCHED_FIFO` priorities (gateway 10/20) effective | Target | Priorities confirmed via `pidin`/`sched` inspection under load | — | NOT VERIFIED | — |
| QNX-PERF-01 | End-to-end latency distribution | Target under load | p50/p95/p99 recorded with method + load description | — | NOT VERIFIED | — |
| QNX-SOAK-01 | Long-duration run (≥1 h) with fault injection | Target | No crash/leak growth; fault log attached | — | NOT VERIFIED | — |
| HW-01 | Actuator integration bench test (no robot motion) | Hardware bench, actuator isolated | Approval-only output proven with scope/log capture | — | BLOCKED (no driver exists) | — |

Latency note: `safetyd` processes IPC serially, so an E-stop can queue behind
one in-flight message (bounded, target-unmeasured). Quantify in QNX-ESTOP-01
before claiming any deadline.

## Safe actuator integration procedure (future, gated)

1. No actuator driver exists today (`docs/engineering-audit.md`). Do not
   improvise one on a powered robot.
2. Bench-only first: actuator disconnected or on a current-limited bench
   supply, wheels/channels mechanically safe, independent physical E-stop
   wired and tested.
3. Prove with logs that actuator commands exist **only** downstream of a
   supervisor approval matching request_id + sequence.
4. Measure braking/stop response with instrumentation; record distributions.
5. Only then consider supervised low-speed motion tests with a spotter and a
   documented risk assessment. This project is not safety-certified; this
   procedure does not make it one.

## Evidence template

```text
Test ID:        QNX-IPC-01
Date (UTC):     YYYY-MM-DDTHH:MM:SSZ
Environment:    SDP version / variant / target (QEMU profile or board rev)
Binary:         sha256 of sentinel-safetyd / sentinel-gateway
Command:        exact command(s) run
Result:         PASS / FAIL (observed output excerpt, secrets redacted)
Limits hit:     none / describe
Operator:       name
```

## Explicit non-claims

- Host C++ tests/benchmarks are **not** QNX evidence.
- QEMU passes are **not** hardware evidence.
- No real-time or safety certification is claimed or implied.
