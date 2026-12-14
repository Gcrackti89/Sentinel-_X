# Protocols

## Agent-to-orchestrator movement proposal (v1)

The agent protocol is distinct from the host-to-QNX gateway protocol below.
Agents exchange structured deterministic decisions with the host orchestrator;
the orchestrator converts only the final validated velocity proposal into the
existing QNX proposal schema. AI messages are never safety approvals and are
never sent directly to actuators.

The canonical validation model is `ai.protocol.AgentCommand`; its published
JSON Schema is
[`protocol/agent-command-v1.schema.json`](../protocol/agent-command-v1.schema.json).
Unknown fields, missing fields, malformed identifiers, non-finite/out-of-range
numeric values, unsupported versions, and oversized hazard lists are rejected.
Commands require:

* `protocol_version` (`1`) and `message_type` (`movement_proposal`)
* `agent_id`, `sequence`, `simulation_timestamp_ms`, and `robot_id`
* `movement_proposal` containing bounded `linear_mps` and `angular_rps`
* `confidence` in `[0, 1]`
* `hazard_information` with a bounded risk score, hazards, nearest obstacle
  distance when known, and a short explanation

Example:

```json
{
  "protocol_version": 1,
  "message_type": "movement_proposal",
  "agent_id": "risk",
  "sequence": 42,
  "simulation_timestamp_ms": 1800000000000,
  "robot_id": "virtual-robot-1",
  "movement_proposal": {"linear_mps": 0.2, "angular_rps": 0.0},
  "confidence": 0.9,
  "hazard_information": {
    "risk_score": 0.1,
    "nearest_obstacle_distance_m": 8.0,
    "hazards": [],
    "summary": "no configured risk trigger detected"
  }
}
```

`simulation_timestamp_ms` is the timestamp from the sensor snapshot that
informed the decision. Sequence numbers are monotonically increasing within an
orchestrator process. The host agent protocol does not replace the target's
independent monotonic freshness checks, command sequence validation, or safety
state machine. Recovery output is still only a proposal; only an independently
configured QNX supervisor can approve motion.

## Host-to-QNX Gateway Protocol

## Scope and trust

This protocol transports **proposals**, not approvals. The QNX safety
supervisor independently makes the approval decision. A gateway response may
report a supervisor decision but must not synthesize one. TCP connectivity is
not authorization. This initial protocol has no authentication or encryption;
deployments must isolate the network or add an approved, provisioned security
layer before use.

The normative v1 message-shape schema is
[`protocol/sentinelx-v1.schema.json`](../protocol/sentinelx-v1.schema.json).
Cross-field timestamp ordering, freshness, sequence, and physical safety checks
are enforced by runtime validators and are not delegated to JSON Schema.

## Framing and resource limits

* UTF-8 JSON, one object per line, terminated by LF (`0x0A`).
* Maximum frame size: 1024 bytes including LF. Reject over-limit or malformed
  frames; do not truncate and continue parsing.
* One request followed by one response per connection. Gateway timeout: 250 ms
  by default (target tuning is required). No unbounded buffering.
* Unknown protocol versions, message types, fields, enum values, and non-finite
  numbers are rejected.
* String values are printable ASCII without escape sequences. This deliberately
  narrower subset is accepted by the fixed-buffer QNX parser.
* Normal proposals use TCP port 8765. Emergency stop uses a distinct TCP port
  8766 served by a higher-priority gateway thread; a target must grant the
  gateway the scheduling permissions needed to start both listeners. Failure
  to start the priority E-stop path prevents gateway startup.
* A host `gateway_ping` on the normal port is answered directly by the gateway
  without sending an IPC message to `safetyd`. It checks gateway reachability,
  not supervisor health or safety authorization.

## Proposal request

```json
{"version":1,"type":"proposal","request_id":"0123456789abcdef0123456789abcdef","sequence":1,"created_at_ms":1800000000000,"expires_at_ms":1800000000500,"linear_mps":0.2,"angular_rps":0.0}
```

Fields are mandatory. `request_id` is exactly 32 lowercase hexadecimal
characters; `sequence` is a positive unsigned 64-bit integer and strictly
increasing across accepted proposals and recovery requests. A valid E-stop
raises the sequence floor. Host clients should derive it from UTC Unix
nanoseconds. The local recovery service must use the same increasing sequence
domain and a value above the current floor.
Clock rollback may cause stale-sequence rejections and must not be worked around
by resetting the supervisor counter. Times are UTC Unix milliseconds and must be
ordered. `linear_mps` and `angular_rps` must be finite and within configured
robot limits. The supervisor also bounds linear and angular acceleration using
target monotonic time. The supervisor checks that the current trusted UTC time
is before `expires_at_ms` and that the command age is within its configured limit. If
clock validity is unknown, reject. Clock skew and expiry policy must be
configured and verified on target.

## Emergency stop

```json
{"version":1,"type":"emergency_stop","request_id":"0123456789abcdef0123456789abcdef","sequence":2,"created_at_ms":1800000000000}
```

E-stop has priority over ordinary proposals and latches the supervisor. The
transport should service E-stop independently from queued normal requests.
E-stop validation does not depend on host clock freshness; a structurally valid
request can latch even when its timestamp is stale.
Normal requests received while latched are rejected. Clearing the latch is an
explicit, separately authorized local recovery operation and is not exposed as
a normal motion proposal.

## Response

```json
{"version":1,"type":"decision","request_id":"0123456789abcdef0123456789abcdef","sequence":1,"decision":"rejected","reason":"stale","state":"STOP"}
```

`decision` is `approved` or `rejected`; reason is a bounded enum/string. The
response must echo the request ID and sequence. A missing, malformed, timed-out,
or mismatched response is a transport error and must never be treated as
approval.

`state` (F-04, additive in v1) reports the supervisor state after the
decision: `NORMAL`, `CAUTION`, `STOP`, `FAULT`, or `UNKNOWN`. It is
optional for backward compatibility: older gateways omit it, and receivers
must then report `UNKNOWN` (not healthy). The portable C++ formatter emits
it; invalid enum values are mapped to `FAULT` (fail-safe reporting). State
is situational awareness only — approval still requires a valid, correlated
decision.

## Gateway reachability ping

```json
{"version":1,"type":"gateway_ping","request_id":"0123456789abcdef0123456789abcdef","sequence":0,"created_at_ms":1800000000000}
```

The ping has its own fixed sequence value (`0`) and does not change or inspect
the safety command sequence. The gateway responds:

```json
{"version":1,"type":"gateway_pong","request_id":"0123456789abcdef0123456789abcdef","sequence":0,"status":"alive"}
```

The host validates the response schema and correlation fields. A failed or
malformed probe marks the gateway connection degraded; it is not retried as a
movement proposal and cannot be interpreted as a safety approval.

## Rejection requirements

Reject malformed or oversized frames, unsupported versions/types, unknown
fields, non-finite/out-of-range velocities, excessive acceleration, invalid
IDs/timestamps, expired/future-dated commands, duplicate or out-of-order
sequences, caution-limit violations, commands in non-operational states, and
any command while STOP/FAULT is latched. Rejection must not update actuator
output. Faults and stale telemetry transition to a safe state according to the
target safety policy.

## QNX mapping

The gateway translates a fully validated frame into a fixed-size C++ IPC
message; it does not pass arbitrary JSON buffers into the safety process. A
QNX-native message ID distinguishes proposal and E-stop. The local health
producer sends sensor timestamps from the target monotonic clock. Only the
separately configured recovery PID can send a recovery request. The supervisor
replies with a fixed-size decision/reason structure. Message size, queueing, channel
permissions, timeout behavior, and priority inheritance must be checked against
the QNX SDP 8.0 APIs and target configuration.
