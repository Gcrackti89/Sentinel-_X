# SentinelX Open-Source Audit

Date: 2026-12-14. Branch: `docs/open-source-readiness` (existing PR #1 branch,
continued — not duplicated). Baseline commit on `main`: `e67e9cf` (Initial
commit). PR branch adds 9 documentation/CI commits on top.

Status vocabulary: **VERIFIED** (ran/inspected here), **PARTIALLY VERIFIED**,
**UNVERIFIED**, **NOT IMPLEMENTED**, **BLOCKED**.

## 1. Architecture

Two-process safety separation (see `docs/architecture.md`, `docs/safety-model.md`):

```text
AI agents (ai/)  --movement proposal only-->  Orchestrator (backend/app/services/)
        |                                          |
        |                                  Transport (mock | QNX TCP)
        v                                          v
SimulationWorld.step() requires          Supervisor decision
matching approved decision               (host mock OR QNX safetyd)
        |                                          |
        +------------>  React dashboard <----------+
                      (REST + WebSocket)
```

- Host vertical slice: **VERIFIED** (tests below).
- QNX target path (`qnx/gateway` -> native IPC -> `qnx/safetyd`): source
  present, **UNVERIFIED** on target; no SDP/QEMU in this environment.

## 2. Module responsibilities

| Area | Responsibility | Status |
|---|---|---|
| `ai/` | Deterministic proposal-only agents (perception, navigation, risk, recovery) + orchestrator sequencing | VERIFIED (host tests) |
| `backend/app/api/routes.py` | REST + WebSocket surface; dispatch, E-stop, recovery, scenarios | VERIFIED (host tests) |
| `backend/app/services/mock_supervisor.py` | Host-only test double for the safety supervisor (explicitly not QNX) | VERIFIED as double; parity with target: PARTIALLY VERIFIED (divergences §10) |
| `backend/app/services/qnx_gateway.py` | TCP framing client to QNX gateway; fail-closed, correlated responses | PARTIALLY VERIFIED (fake-server tests; no real gateway) |
| `backend/app/services/orchestrator.py`, `event_service.py`, `metrics.py`, `telemetry.py` | Command conversion, events, metrics, telemetry mapping | VERIFIED (host tests) |
| `simulation/` | NumPy differential-drive world, obstacles, scenarios, sensors | VERIFIED (host tests) |
| `dashboard/` (React + TS + Vite) | Operator UI: state, map, safety panel, controls, charts | PARTIALLY VERIFIED (typecheck + production build; **no frontend tests exist**) |
| `protocol/` | JSON schemas for agent commands and host-to-QNX messages (v1) | VERIFIED (parity tests for proposal/agent defs; decision def updated for F-04) |
| `qnx/common`, `qnx/safetyd`, `qnx/gateway/protocol_parser.cpp`, `qnx/simulator` | Portable C++17 safety core (validator, state machine, supervisor, watchdogs, parser, unicycle model) | VERIFIED on host (g++); QNX-only files (IPC servers, TCP listeners) UNVERIFIED |
| `qnx/gateway/tcp_server.cpp`, `ipc_client.cpp`, `qnx/safetyd/ipc_server.cpp`, `main.cpp`s | QNX sockets/Named IPC, `INADDR_ANY` binds, PID gates | NOT VERIFIED (never compiled here); network auth NOT IMPLEMENTED |
| `tests/` | Python unit + integration suites | VERIFIED (66 passed after hardening) |
| `scripts/` | Setup/start/QEMU helpers | PARTIALLY VERIFIED (setup exercised previously; QEMU script BLOCKED without SDP) |

## 3. Code quality

- Python: Ruff clean (`E,F,I,UP`, line-length 88, `pyproject.toml`),
  strict Pydantic schemas (`extra=forbid`, finite-value validators),
  `mypy` NOT VERIFIED (machine Application Control blocked venv DLL in the
  2026-12-13 audit; not re-run in this pass).
- C++ portable core: `-Wall -Wextra -Wpedantic` host builds clean;
  assert-based harness; fixed buffers/bounded frames throughout.
- Frontend: strict TS (`noUnusedLocals/Parameters`), production build is
  typecheck+bundle; no lint/test script (**gap**, documented).
- Dashboard/API version skew: backend `0.2.0` vs dashboard package `0.1.0`
  (cosmetic; see release notes).

## 4. Test coverage evidence (this pass, 2026-12-14)

| Command | Environment | Result |
|---|---|---|
| `.venv\Scripts\python.exe -m pytest -q` (3.12.10) | Windows host, repo `.venv` | **66 passed**, 1 warning (Starlette `httpx` deprecation) |
| Fresh venv from `requirements.txt` only, then `pytest -q` | Clean venv, Python 3.12.10 | **66 passed** (clean-install verification for F-07) |
| `.venv\Scripts\python.exe -m ruff check .` | Host | Passed |
| `python scripts/secret_scan.py` (+ `--history` pattern scan) | Host | No high-confidence findings (details in readiness report) |
| Dashboard `npm run build` | Host (Node 26.15.0) | Re-run in final verification (see readiness report) |
| `make -C qnx host-test / host-simulator / host-benchmark` | WSL2 Ubuntu g++ | Re-run in final verification (see readiness report) |
| `make -C qnx qnx` | No SDP | Correctly refuses (config gate) — target **BLOCKED** |

Baseline before hardening changes: 55 passed. Added: auth (6), state
propagation, validation, concurrency hardening tests (5) = 66.

## 5. Dependency assessment

- Python: ranges in `requirements.txt` + `backend/requirements.txt`;
  **new** `requirements.lock` (27 pinned packages, generated from a fresh
  venv install; hashes not pinned). Verified clean install.
- npm: `package-lock.json` retained; `npm ci` in CI. Dashboard has no test
  framework — build is the only gate.
- Known warning: `StarletteDeprecationWarning` recommends `httpx2` for
  `TestClient`. Non-failing; migration deferred (F-07 note), do not churn
  test deps mid-hardening without a dedicated change.
- Licenses: see `THIRD_PARTY_NOTICES.md` (direct deps extracted from package
  metadata; `certifi` MPL-2.0 flagged for maintainer confirmation).

## 6. Security findings

| ID | Finding | Status after this pass |
|---|---|---|
| F-03 | Unauthenticated control plane (FastAPI + plaintext TCP gateway on `INADDR_ANY`) | Host API: token+timestamp+nonce auth implemented (opt-in via `SENTINELX_CONTROL_TOKEN`, tests pass). QNX TCP: **NOT IMPLEMENTED** — keep loopback/firewalled link; TLS+mTLS is the target design. |
| F-04 | Supervisor state dropped in QNX mode (`UNKNOWN`) | Fixed host+portable-core: additive `state` in decision frames (C++ formatter + Python schema/gateway + JSON schema), tests pass. Target runtime still UNVERIFIED. |
| F-05 | PID-based trust for health/recovery | Documented; no code change possible without QNX credential APIs. **PARTIALLY VERIFIED** (source inspection). |
| F-06 | Host mock vs target divergence | Formal matrix now in `docs/safety-model.md` update + readiness report. Behavior unchanged (intentional divergences kept explicit). |
| F-07 | Unpinned Python deps; httpx deprecation | `requirements.lock` added + clean-install verified. httpx2 migration deferred/documented. |
| F-08 | Heartbeat proves gateway only, not safetyd | Fixed reporting: `gateway_connected` vs `safetyd_state`/`safetyd_valid` distinguished in `connection_status`; failures clear stale state. Tests pass. |
| — | NaN validation-error response crashed with 500 (found by new test) | Fixed: sanitized `RequestValidationError` handler returns 422 without echoing input. |
| — | Secrets in tree/history | Pattern scan (working tree + all 10 reachable commits): **no high-confidence findings**; only `.env.example` (placeholders) ever tracked. Gitleaks not installed locally — scanner script provided for CI/local use. Maintainer should still run `--history` after any new credential-adjacent work. |

## 7. Documentation completeness

Existing: architecture, safety model, protocol spec, API, installation,
testing, QNX integration, fault injection, roadmap, system design,
engineering audits (2026-12-13), demo/devpost drafts — generally accurate
and unusually honest about limitations. Gaps fixed/added in this pass:
README architecture diagram + verification status, `CHANGELOG.md`,
`docs/SECRETS_AND_CONFIGURATION.md`, `docs/OPEN_SOURCE_AUDIT.md` (this file),
`docs/QNX_TARGET_VALIDATION_PLAN.md`, `docs/RELEASE_CHECKLIST.md`,
`docs/MAINTAINERS_GUIDE.md`, `docs/CONTRIBUTOR_TESTING_GUIDE.md`,
`docs/LICENSE_AND_ATTRIBUTION_REVIEW.md`, `docs/THIRD_PARTY_LICENSE_REVIEW.md`,
`THIRD_PARTY_NOTICES.md`, `docs/releases/v0.1.0.md`,
`docs/OPEN_SOURCE_READINESS_REPORT.md`, GitHub community files completion
(CODEOWNERS, dependabot, issue config). Known stale items corrected with
notes: `audit-report-2026-12-13.md` "No CI" (historical), F-06 mock-recovery
wording.

## 8. License review

MIT preserved unchanged. Direct-dependency licenses inventoried in
`THIRD_PARTY_NOTICES.md`; review in `docs/LICENSE_AND_ATTRIBUTION_REVIEW.md`.
Copyright-holder confirmation and `CITATION.cff` metadata are maintainer
decisions (not invented here). No vendored third-party C++ found.

## 9. Missing implementation

- QNX SDP 8.0 build/runtime, native IPC verification, QEMU: **BLOCKED**.
- Authenticated/encrypted QNX transport: **NOT IMPLEMENTED**.
- `ChannelCreate`/`ConnectAttach` IPC variant (if required): NOT IMPLEMENTED.
- Target sensor/health producer, recovery service, actuator driver,
  physical E-stop: **NOT IMPLEMENTED** (by design — prototype only).
- Dashboard unit/e2e tests: NOT IMPLEMENTED (no test script/framework).
- Python `mypy` gate: UNVERIFIED in this environment.

## 10. Deployment limitations

- Host dev only: backend on loopback, Vite on `127.0.0.1:5173`, mock
  transport default. No Docker/compose; no production deployment story.
- Mock/target divergences (F-06): mock starts `READY` and has no
  acceleration limits, no `CAUTION`, rejects (not latches) unsafe clearance,
  single watchdog; C++ core starts latched `Stop`, enforces acceleration +
  caution speed caps, latches `Stop` on unsafe clearance/agent timeout, and
  has separate recovery vs E-stop-reset paths. Never use mock approvals to
  predict target decisions.
- QNX gateway binds all interfaces with plaintext protocol — dedicated
  firewalled link only, never untrusted networks.

## 11. QNX verification limitations

No `q++`/`qcc`/QEMU/SDP in this environment; `make qnx` gate correctly
refuses. All QNX-specific execution claims remain **UNVERIFIED**. Portable
core host results (tests, simulator, sanitizers, benchmark) are host
evidence only. Full matrix: `docs/QNX_TARGET_VALIDATION_PLAN.md`.

## 12. Recommended priorities

1. Maintainer: review/merge PR #1 after CI green; set repo About/topics;
   enable Dependabot alerts + private vulnerability reporting; consider
   branch protection (single-maintainer-friendly settings).
2. Run `scripts/secret_scan.py --history` in CI/locally after any
   credential-adjacent change; rotate anything ever committed (none found).
3. Confirm MIT copyright line; decide on `CITATION.cff`.
4. QNX SDP bring-up per `docs/QNX_TARGET_VALIDATION_PLAN.md` (build ->
   IPC -> E-stop priority -> watchdogs -> latency), then TLS/mTLS transport.
5. Frontend test harness (Vitest) + `typecheck`/`test` scripts.
6. Decide mock/target parity policy per deployment (F-06); consider
   fail-closed mock startup as a separate reviewed change.
7. `httpx2` TestClient migration in a dedicated dependency PR.
