# Progress — Open-Source Launch & Hardening (PR #1 branch)

Branch: `docs/open-source-readiness` (existing PR #1 branch, continued).
Date: 2026-12-14. Baseline `main`: `e67e9cf`.

## Phase 1 — Repository audit: DONE

- Fetched origin; found `origin/docs/open-source-readiness` with 9 commits
  (community files, CI, README links, readiness doc) on top of `main`.
  No `gh` CLI locally — PR inspected via branch commits/diff.
- Checked out the existing branch (clean tree, no user changes discarded).
- Full inventory: `ai/`, `backend/`, `dashboard/`, `docs/`, `protocol/`,
  `qnx/`, `scripts/`, `simulation/`, `tests/`, `.github/`, root configs.
  Report: `docs/OPEN_SOURCE_AUDIT.md`. Two read-only subagent audits
  (C++ core, dashboard/docs) integrated.
- Baseline before changes: 55 Python tests passed (`.venv` Python 3.12.10).

## Phase 2 — Security & secret audit: DONE (host side)

- Working-tree pattern scan + per-commit history scan (10 reachable
  commits): no high-confidence secret patterns; only `.env.example`
  (placeholders) ever tracked. No `.env`/`.pem`/`.key`/`id_rsa` in history.
- Added `scripts/secret_scan.py` (tree + `--history`, values never printed),
  hardened `.gitignore`, documented `docs/SECRETS_AND_CONFIGURATION.md`.
- Note: gitleaks binary is not installed locally; the script is the
  dependency-free equivalent and runs in CI. Re-run after credential work.

## Phase 3 — License review: DONE (maintainer confirmations open)

- MIT preserved unchanged. Direct-dependency licenses extracted from
  installed metadata → `THIRD_PARTY_NOTICES.md`,
  `docs/LICENSE_AND_ATTRIBUTION_REVIEW.md`,
  `docs/THIRD_PARTY_LICENSE_REVIEW.md`.
- Flagged for maintainer: copyright-holder line confirmation, `certifi`
  MPL-2.0 note, `CITATION.cff` (not invented), favicon provenance.

## Phase 4 — Documentation: DONE

- README rewritten (problem/architecture diagram/features/setup/verification
  status/security/community). `CHANGELOG.md` + `docs/releases/v0.1.0.md`
  prepared (pre-release, unpublished). Existing docs updated:
  safety model (F-06 matrix, F-04/F-08), protocol spec (`state` field),
  API (auth), installation (lockfile, Vite vars).

## Phase 5 — GitHub community infrastructure: DONE

- Preserved existing `.github/` files from PR branch; added
  `CODEOWNERS` (`@Gcrackti89`, verified owner), `dependabot.yml`
  (pip/npm/actions, weekly), `ISSUE_TEMPLATE/config.yml`; upgraded PR
  template (security/safety/host-QNX sections) and CONTRIBUTING pointers.

## Phase 6 — CI: DONE (workflow file; GitHub run pending merge/push)

- Jobs: Python (Ruff+pytest), Dashboard (npm ci + build), Portable C++
  happy path renamed honestly (host-test + host-simulator + sanitized),
  Security (secret scan `--history`, fetch-depth 0). `contents: read` only.
  Action tags (not SHAs — SHAs unverifiable offline); Dependabot tracks them.

## Phase 7 — Safety/security hardening: DONE (host + portable core)

- F-03 host: `backend/app/auth.py` ControlAuth — constant-time token,
  timestamp window, single-use nonce; enforced on all mutating endpoints +
  WebSocket query token; CORS extended; startup warning when unset.
  QNX TCP auth/TLS: NOT IMPLEMENTED (documented, firewalled-link only).
- F-04: additive `state` in decision frames end-to-end (C++ formatter,
  JSON schema, Pydantic, gateway). Missing state → `UNKNOWN`, never healthy.
- F-05: documented (PID trust locations); no unverifiable code change.
- F-06: formal divergence matrix in safety model; behavior unchanged.
- F-07: `requirements.lock` from fresh venv (27 pins) + clean-install test
  pass; npm lock retained. httpx2 migration deferred/documented.
- F-08: `gateway_connected` vs `safetyd_state/safetyd_valid` +
  `last_safetyd_state_ms`; failures clear stale state.
- Extra fix found by new tests: sanitized 422 handler (NaN input previously
  crashed error serialization with HTTP 500).

## Phase 8 — Safety testing: DONE (host-feasible set)

- New: `tests/unit/test_auth.py` (6), `tests/integration/test_safety_hardening.py`
  (state propagation ×3, malformed/missing/NaN input, concurrency smoke).
- Suite: 55 → **66 passed**; Ruff clean. Existing E-stop/watchdog/replay
  coverage retained unchanged.

## Phase 9 — QNX validation: PLAN written, execution BLOCKED

- `docs/QNX_TARGET_VALIDATION_PLAN.md`: SDP requirements, build gate, IPC
  API decision (`name_attach` vs `ChannelCreate`/`ConnectAttach`), test
  matrix (all BLOCKED/NOT VERIFIED), evidence template. No fabricated results.

## Phase 10 — Quality/docs: DONE

- `docs/RELEASE_CHECKLIST.md`, `docs/MAINTAINERS_GUIDE.md`,
  `docs/CONTRIBUTOR_TESTING_GUIDE.md` created; cross-links added.

## Phase 11 — GitHub settings: MANUAL (cannot do without gh/admin UI)

- Exact steps (About/topics, Discussions, Dependabot alerts, private vuln
  reporting, branch protection) in `docs/MAINTAINERS_GUIDE.md` and the
  readiness report. `gh` not installed; no settings were changed remotely.

## Phase 12 — Release v0.1.0: PREPARED, NOT PUBLISHED

- `CHANGELOG.md`, `docs/releases/v0.1.0.md`; suggested tag `v0.1.0`.
  Publish only after CI green + maintainer approval (pre-release).

## Phase 13 — Readiness report: DONE

- `docs/OPEN_SOURCE_READINESS_REPORT.md` with per-component verdicts and
  today's evidence. Verdict: **RELEASE CANDIDATE** (host scope) — see report
  justification and blockers.

## Verification evidence (2026-12-14, this machine)

| Check | Result |
|---|---|
| `pytest -q` (repo `.venv`, Py 3.12.10) | 66 passed, 1 warning |
| Fresh venv from `requirements.txt` + `pytest -q` | 66 passed |
| `ruff check .` | Passed |
| `secret_scan.py --history` | No findings (exit 0) |
| Dashboard `npm run build` (Node 26.15.0) | Passed (2202 modules) |
| WSL g++ 15.2.0 `make host-test/host-simulator/host-test-sanitized/host-benchmark` | All exit 0 (host-only numbers in report) |
| `make -C qnx qnx` | Correctly gated (no SDP) — BLOCKED |

## Remaining blockers / maintainer actions

1. Review + merge PR #1 after GitHub CI passes (`85fa36b..b51934f` pushed
   2026-12-14; commits `e473e20`, `0e98689`, `b51934f` — verify remote CI).
2. GitHub settings (Phase 11 steps); confirm copyright line; `CITATION.cff` decision.
3. QNX SDP bring-up per validation plan; TLS/mTLS transport design.
4. Frontend test harness; `httpx2` migration (dedicated PRs).
5. Publish v0.1.0 only after the above gates that apply.
