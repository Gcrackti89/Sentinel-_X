# Secrets and Configuration

How SentinelX handles credentials and environment configuration, and what
must never be committed.

## Principles

- Real credentials live **outside Git**: in the operator's environment, a
  secret manager, or a local `.env` file that is git-ignored.
- `.env.example` is the only tracked env file and contains placeholders only.
- API keys, tokens, and passwords are never logged. Auth failures return a
  machine-readable reason code, never the presented or expected value.

## Environment variables

The backend reads configuration from environment variables only (there is no
`.env` file loader in the service). See `.env.example` for the full list.
Security-relevant variables:

| Variable | Purpose | Default |
|---|---|---|
| `SENTINELX_CONTROL_TOKEN` | Shared secret required on mutating (POST) control endpoints and the telemetry WebSocket when set. Minimum 16 characters. | unset = auth disabled (loopback development only) |
| `SENTINELX_CONTROL_REQUEST_MAX_AGE_S` | Maximum accepted clock skew for control-request timestamps (anti-replay window). | `30.0` |
| `SENTINELX_TRANSPORT` | `mock` (host double) or `qnx`. There is no silent fallback. | `mock` |
| `SENTINELX_QNX_HOST`, `SENTINELX_QNX_PORT`, `SENTINELX_QNX_ESTOP_PORT` | QNX gateway address. Keep on a dedicated, firewalled link; the gateway protocol itself is unauthenticated plaintext (see below). | `127.0.0.1`, `8765`, `8766` |
| `SENTINELX_HEALTH_PID`, `SENTINELX_RECOVERY_PID` (target-side only) | Trusted local PID identities for QNX `safetyd` health/recovery IPC. Numeric PID trust is weak (F-05); protect process launch accordingly. | required on target |

Dashboard (build-time, bundled into client JS — **not** server secrets):

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | API base URL (default `http://127.0.0.1:8000/api`). |
| `VITE_SENTINELX_CONTROL_TOKEN` | Same control token, sent as `X-SentinelX-Control-Token` with timestamp+nonce headers. Anyone with dashboard JS access can read it; treat the dashboard host as trusted. |

## Control-plane authentication (F-03, host side)

When `SENTINELX_CONTROL_TOKEN` is set:

- Every mutating endpoint (`POST /api/proposals`, `/robot/start`,
  `/robot/stop`, `/agents/tick`, `/safety/emergency-stop`, `/safety/reset`,
  `/scenarios/{id}/run`, `/simulation/step`, `/simulation/reset`) requires:
  - `X-SentinelX-Control-Token` — constant-time compared (`hmac.compare_digest`).
  - `X-SentinelX-Timestamp-Ms` — within `SENTINELX_CONTROL_REQUEST_MAX_AGE_S`
    of server time.
  - `X-SentinelX-Nonce` — 16–128 chars, single-use (replay is rejected).
- Failures return `401` with a reason code such as `invalid_control_token`,
  `stale_control_timestamp`, or `replayed_control_nonce`.
- The telemetry WebSocket requires `?control_token=...` (browsers cannot set
  WS headers). Token-in-URL is a known weakness for logs/proxies; prefer
  header auth for non-browser clients.
- Read-only GET endpoints stay open for local status/dashboards; do not
  expose them to untrusted networks either (they disclose telemetry).

When the token is **unset**, mutating endpoints are unauthenticated and the
service logs a startup warning. In that mode the backend **must** bind to
loopback (`--host 127.0.0.1`) and must not be reachable from untrusted
networks. A physical, independent E-stop remains mandatory for any real
robot; the HTTP E-stop is a host-prototype convenience, not a safety device.

## What this does NOT fix

- The host-to-QNX TCP gateway protocol is plaintext and unauthenticated.
  Token auth above protects the FastAPI surface only. For QNX networking,
  migrate to TLS 1.3 with mutual authentication on the dedicated link where
  the SDP toolchain supports it; never downgrade silently to plaintext.
  See `docs/QNX_TARGET_VALIDATION_PLAN.md`.
- Host mock supervisor behavior is not evidence of QNX target behavior.

## Secret scanning

- `scripts/secret_scan.py` (no dependencies) scans tracked files for
  high-confidence patterns and, with `--history`, every reachable commit.
  It prints rule names and locations only, never values. Run it before
  pushing and in CI (see `.github/workflows/ci.yml`, security job).
- `.gitignore` excludes `.env*` (except `.env.example`), key/cert files,
  logs, and build output.

## If a credential is ever committed

1. **Rotate/revoke it immediately** — removing it from `HEAD` does not remove
   it from history.
2. Record the affected file and commit (never the value) in the incident
   notes.
3. Purge history only with explicit maintainer approval (history rewrite is
   destructive and requires force-push coordination).
4. Re-scan with `python scripts/secret_scan.py --history`.

## Generating a control token

```powershell
# PowerShell (32 random bytes, hex)
-join ((1..32 | ForEach-Object { '{0:x2}' -f (Get-Random -Max 256) }))
```

```bash
# Linux/WSL
openssl rand -hex 32
```

Store the result in the deployment environment (or local `.env`), never in
source control.
