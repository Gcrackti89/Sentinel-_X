# QNX 8.0 Integration

## Current process scope

The QNX targets are `sentinel-safetyd`, `sentinel-gateway`, and
`sentinel-simulator`. The supervisor and gateway use fixed-size `IpcRequest`
and `IpcResponse` structures. The gateway accepts bounded, newline-delimited
proposal and emergency-stop frames; the native supervisor owns decisions.

The current native IPC implementation uses QNX named-service wrappers
(`name_attach`/`name_open`) and `MsgReceive`/`MsgSend`/`MsgReply`. It does not
yet use direct `ChannelCreate`/`ConnectAttach` calls. QNX SDP 8.0 documentation
is required to verify signatures, message-length semantics, timeout behavior,
priority rules, and the migration to direct APIs before target use.

The gateway keeps emergency stop on a separate higher-priority listener. It
configures `SCHED_FIFO` explicitly and refuses startup if the scheduling setup
fails. The actual QNX permissions, priority ranges, socket library flags, and
end-to-end E-stop latency must be checked against the installed SDP and target
configuration.

## Sensor and recovery processes

`sentinel-safetyd` requires two distinct process IDs:

* `SENTINELX_HEALTH_PID`: trusted local sensor/health producer.
* `SENTINELX_RECOVERY_PID`: trusted local recovery operator/service.

The health producer sends `HealthHeartbeat` messages containing
`sensor_monotonic_ms` from the target monotonic clock and its minimum measured
obstacle clearance. A heartbeat with a stale/future timestamp or invalid range
is rejected. Recovery is an internal fixed-size IPC message; it is not exposed
by the TCP gateway. The supervisor accepts it only from the configured recovery
PID and only with a fresh sensor snapshot and live watchdog.

An agent-activity watchdog is refreshed by approved proposals, not sensor
heartbeats. If approved proposal activity stops past its deadline, `safetyd`
latches `STOP`.

Neither producer is included. PID provisioning alone is not a robust identity
system: deployment must protect process launch, PID lifecycle, channel access,
and recovery authorization. A PID reuse or compromised local producer defeats
this prototype trust assumption.

## Build configuration

No QNX compiler, SDK documentation, QNX target, or QEMU image is installed in
the current development environment. The Makefile intentionally has no guessed
target variant or language-standard option. Consult the installed SDP 8.0
compiler documentation and provide its values explicitly:

```sh
make -C qnx qnx \
  QNX_VARIANT="documented_target_variant" \
  QNX_VARIANT_OPTION="documented_variant_option_prefix" \
  QNX_CXXFLAGS="documented_supported_C++_flags" \
  QNX_GATEWAY_LDFLAGS="documented_socket_link_flags"
```

`QXX` defaults to `q++` and can be overridden with the compiler driver path
provided by the installation. Do not copy a variant or option from another
QNX release. The QNX targets are unverified until built with the actual SDP
8.0 toolchain.

## Host-only harness and simulator

`make -C qnx host-test host-simulator` builds the portable safety core,
protocol parser, tests, and an in-process virtual robot using the host C++
compiler. The simulator feeds generated sensor samples and proposals directly
to the core. It is not a substitute for three independent QNX processes and
does not validate native IPC, QNX scheduling, target sensors, or actuators.

## QEMU and deployment

There is no bundled QNX image/BSP or known-compatible QEMU machine profile.
Select an SDP 8.0 x86_64 image supported by the installed SDK, and follow that
image/BSP's documented QEMU launch procedure; do not infer a boot command from
the host simulator. After building, deploy `build/sentinel-safetyd`,
`build/sentinel-gateway`, and the separately identified simulator binary to
the target image.

For a deployment test, provision the health and recovery processes and their
distinct PIDs first; start `sentinel-safetyd`, then `sentinel-gateway`; verify
the target sensor heartbeat, local recovery authorization, and E-stop path;
only then connect the host API. The simulator currently runs a local copy of
the supervisor and does not send IPC to `sentinel-safetyd`.

There is no actuator driver, physical E-stop wiring, trusted health producer,
recovery daemon, authenticated network setup, production startup policy, or
safety certification evidence. No QNX build or execution result is claimed.

## Verification audit (2026-12-13)

The audit host has no `qcc`, `q++`, QNX SDP installation directory, or
`qemu-system-x86_64`. `make -C qnx qnx` was checked under WSL and stopped at the
Makefile's required target-configuration gate because no documented SDP values
are available. No QNX binary was produced, no QEMU image was booted, and no
native IPC or target timing result exists. The GNU C++17 host harness passed;
its results are explicitly separate from QNX verification in
[`testing.md`](testing.md).
