# Changelog

All notable changes to SentinelX are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions are
pre-release prototypes until QNX target validation exists.

## [0.1.0] - 2026-12-14 (unreleased candidate)

Initial public engineering-prototype release candidate. **Pre-release /
experimental.** Not safety-certified; do not connect to physical actuators.

### Added

- Host vertical slice: deterministic proposal-only AI agents, FastAPI
  REST/WebSocket API, host-only mock supervisor, NumPy differential-drive
  simulator with 10 fault-injection scenarios, React dashboard.
- Portable C++17 safety core (`qnx/` portable sources): validator, state
  machine, supervisor, watchdogs, bounded JSON protocol parser, in-process
  simulator, host tests/benchmark/sanitizer target.
- GitHub community infrastructure: contributing guide, code of conduct,
  security policy, issue/PR templates, CODEOWNERS, Dependabot config,
  GitHub Actions CI (Python, dashboard build, portable C++, secret scan).
- Open-source documentation set: architecture diagram, secrets/configuration
  guide, third-party notices, QNX target validation plan, maintainer and
  contributor testing guides, release checklist, readiness report.

### Changed (hardening pass, PR #1 branch)

- F-03 (host side): optional-but-enforced control-plane authentication —
  `SENTINELX_CONTROL_TOKEN` with constant-time comparison, timestamp window,
  and single-use nonce anti-replay on all mutating endpoints and the
  telemetry WebSocket. Unset token = loopback-only development mode with a
  startup warning.
- F-04: decision frames now carry additive `state`
  (`NORMAL/CAUTION/STOP/FAULT`) from the C++ formatter through the Python
  gateway/schema to the dashboard. Old frames without `state` still validate
  and report `UNKNOWN`.
- F-08: gateway liveness reporting distinguishes TCP gateway reachability
  from safetyd state validity (`gateway_connected`, `safetyd_state`,
  `safetyd_valid`); failed exchanges clear stale state.
- Validation errors are sanitized (no echoing of non-JSON input such as
  `NaN` into error responses, which previously crashed with HTTP 500).
- Reproducible Python installs: pinned `requirements.lock` generated from a
  fresh venv (F-07); npm lockfile retained.
- `scripts/secret_scan.py`: dependency-free high-confidence secret scanner
  for the working tree and full Git history (values never printed).

### Known limitations

- QNX SDP 8.0 build/IPC/QEMU: **not verified (blocked)** — no target evidence.
- Host↔QNX gateway transport: plaintext, unauthenticated; dedicated
  firewalled link only. TLS/mTLS design pending target work.
- PID-based health/recovery trust on target: weak, documented (F-05).
- Host mock diverges from target core by design (see safety model matrix).
- No target telemetry producer, recovery service, actuator driver, or
  physical E-stop. Dashboard has no unit tests (build/typecheck only).

### Security

- No credentials were found in the working tree or reachable Git history by
  the pattern scan run for this release (see readiness report for scope and
  limits). `.gitignore` hardened; `.env.example` placeholders only.
- If you ever commit a credential: rotate it immediately — deleting it from
  the latest commit does not purge history.
