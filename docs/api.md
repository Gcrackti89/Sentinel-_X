# Backend API

The FastAPI application exposes interactive OpenAPI documentation at
`/docs` and the OpenAPI document at `/openapi.json`. The routes below are
mounted under `/api` unless a root-level WebSocket path is shown.

## Trust and operating modes

`SENTINELX_TRANSPORT=mock` selects the explicitly labelled host development
supervisor and simulation. `SENTINELX_TRANSPORT=qnx` selects the TCP transport
to the QNX gateway; it never falls back to mock. The gateway only transports
proposals. Only the QNX safety supervisor can approve movement in QNX mode.

The current QNX integration does not provide target telemetry or a remote
fault-reset protocol. Accordingly, simulation and agent-tick routes that
require simulation telemetry are unavailable in QNX mode, and QNX reset is
restricted to the separately authorized target recovery procedure. A gateway
heartbeat confirms only that the TCP gateway answered a reachability probe;
it does not indicate `safetyd` health or authorize movement.

When `SENTINELX_CONTROL_TOKEN` is configured (16+ characters), mutating
endpoints (`POST` proposals, robot start/stop, agent tick, emergency-stop,
safety reset, scenario run, simulation step/reset) require
`X-SentinelX-Control-Token`, a fresh `X-SentinelX-Timestamp-Ms`, and a
single-use `X-SentinelX-Nonce`; failures return `401` with a reason code.
The telemetry WebSocket then requires `?control_token=...`. Read-only GETs
stay open. When the token is unset, mutating endpoints are unauthenticated
(the service logs a startup warning): keep the development server bound to
loopback and do not expose it to other hosts. CORS is not an authorization
mechanism. See `SECRETS_AND_CONFIGURATION.md`. Validation errors return
`422` with sanitized error objects (input values are never echoed).

## REST endpoints

| Method and path | Behavior |
| --- | --- |
| `GET /api/health` | Backend, transport mode, safety state, and QNX gateway connection status. |
| `GET /api/robot/state` | Transport, current telemetry (or `null` when unavailable), agent status, and safety state. `GET /api/state` remains as a compatibility alias. |
| `GET /api/agents` | Agent availability, latest status, and health. |
| `GET /api/safety/state` | Safety state, authority label, transport, and gateway status. |
| `GET /api/events?limit=50` | Recent structured events; `limit` is 1–200. |
| `GET /api/metrics` | Uptime, bounded counters, exchange timings, and gateway status. |
| `GET /api/telemetry` | Latest telemetry; returns 503 when target telemetry is not integrated. |
| `GET /api/scenarios` | Available scenarios and whether local simulation is available. |
| `POST /api/robot/start` | Runs one agent proposal cycle. This is not a persistent background start command. |
| `POST /api/robot/stop` | Submits a zero-velocity proposal through the selected supervisor. Use E-stop for an emergency stop. |
| `POST /api/proposals` | Submit a velocity proposal for independent supervisor review. |
| `POST /api/agents/tick` | Runs one agent cycle and submits its proposal for safety review; requires host simulation telemetry currently. |
| `POST /api/safety/emergency-stop` | Sends an E-stop on the dedicated priority transport. A transport failure means delivery is unconfirmed. |
| `POST /api/safety/reset` | Host-mock-only recovery request; requires `{"confirm":true}`. It cannot clear a latched E-stop. QNX mode returns 409. |
| `POST /api/scenarios/{scenario_id}/run` | Runs a configured scenario in host mock mode only; QNX mode returns 409 rather than substituting simulation. |
| `POST /api/simulation/step` | Runs a fresh mock agent cycle and advances only after a matching movement approval. |
| `POST /api/simulation/reset` | Resets the host simulation pose and environment to the default scenario; does not clear a safety fault or E-stop latch. QNX mode returns 409. |

Velocity proposals use JSON:

```json
{"linear_mps":0.2,"angular_rps":0.0}
```

Proposal responses include the validated proposal and the supervisor's
decision. A rejected decision is not applied to the simulation. Invalid input
returns FastAPI's 422 validation response. Gateway unavailability or an
invalid/mismatched response returns 503; neither is converted to approval.

Scenario execution response includes `scenario_id`, `scenario`, `transport`,
and `mode_label` (`HOST MOCK — NOT QNX`), plus the result/decision appropriate
to that scenario.

## WebSocket telemetry and events

Connect to `ws://<host>:<port>/ws/telemetry`. The existing
`/api/ws` event-only endpoint remains available for compatibility.

The telemetry socket sends an initial `snapshot` containing `state` and recent
`events`, then `telemetry` frames every 500 ms when the socket is keeping up:

```json
{
  "type": "telemetry",
  "state": {
    "transport": "mock",
    "safety_state": "READY",
    "telemetry": {
      "x_m": 1.0,
      "y_m": 2.0,
      "heading_rad": 0.0,
      "linear_mps": 0.0,
      "angular_rps": 0.0,
      "obstacle_distance_m": 5.0,
      "battery_pct": 100.0,
      "state": "READY",
      "timestamp_ms": 1800000000000
    },
    "agents": []
  },
  "sensors": {
    "timestamp_ms": 1800000000000,
    "obstacle_distance_m": 5.0,
    "lidar_bearings_rad": [],
    "lidar_ranges_m": []
  },
  "metrics": {"uptime_seconds": 1.0, "counters": {}, "latency_ms": {}}
}
```

Events are sent as `{"type":"event","event":{...}}`. The event categories
include command decisions, agent status, safety transitions, and faults. The
server bounds per-client buffering and send time; a slow client is disconnected
with close code 1013 and must reconnect to receive a fresh snapshot. In QNX
mode, unavailable target telemetry and agent state remain `null`/empty rather
than being populated from a host simulation.

## Gateway connection behavior

The host gateway client uses one bounded, newline-delimited protocol frame per
TCP connection, validates response schema and request correlation, tracks
strictly increasing command sequence values, and does not automatically retry
uncertain movement commands. A background `gateway_ping`/`gateway_pong` probe
tracks listener reachability and retries with capped backoff. The probe uses
sequence zero in a separate message type; it does not touch the supervisor's
command sequence or safety state. See
[`protocol-spec.md`](protocol-spec.md) for wire formats and limits.
