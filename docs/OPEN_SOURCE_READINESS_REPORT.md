# SentinelX Open-Source Readiness Report

Date: 2026-12-14. Branch: `docs/open-source-readiness` (PR #1). This report
supersedes the checklist in `docs/OPEN_SOURCE_READINESS.md` (kept for history).

Verdict vocabulary per component: **PASS / FAIL / BLOCKED / NOT IMPLEMENTED /
NOT VERIFIED**. Unexecuted checks are never marked PASS.

## A. Repository status

- Visibility: public (per existing readiness doc; unchanged here).
- Default branch: `main` (`e67e9cf`). Work branch: `docs/open-source-readiness`
  (9 pre-existing commits + this hardening pass; PR #1 continued, no duplicate).
- License: MIT, preserved unchanged. Copyright-holder confirmation pending
  (maintainer action).
- Documentation: complete for host scope (README, guides, audits, plans).
- Community files: CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, issue templates
  (+config), PR template, CODEOWNERS, Dependabot — present.
- CI: workflow defined (`.github/workflows/ci.yml`); **GitHub run NOT VERIFIED**
  from this machine (`gh` unavailable; CI will run on push/PR).
- Security configuration: `.gitignore` hardened, secret scanner in CI,
  host control-token auth implemented; Dependabot/private-reporting are
  maintainer UI actions (see §F).

## B. Implementation status

| Component | Verdict | Evidence |
|---|---|---|
| Host agents/orchestrator/mock supervisor/simulator | PASS (host) | 66 pytest incl. safety suites |
| FastAPI REST/WebSocket + control auth (F-03 host) | PASS (host, opt-in token) | `tests/unit/test_auth.py`; unset-token loopback warning |
| QNX gateway client state reporting (F-04) | PASS (host/fake gateway) | `test_safety_hardening.py`; target NOT VERIFIED |
| Gateway-vs-safetyd liveness (F-08) | PASS (host) | `connection_status` fields + tests |
| Portable C++ core (host g++) | PASS (host) | host-test, simulator, sanitized, benchmark (WSL) |
| Dashboard build | PASS | `npm run build` exit 0; **no frontend tests — NOT IMPLEMENTED** |
| CLI-less QNX build/IPC/QEMU/scheduling | BLOCKED | No SDP; Makefile gate refuses correctly |
| Authenticated/encrypted QNX transport | NOT IMPLEMENTED | Plaintext gateway; firewalled-link mitigation only |
| PID-trust replacement (F-05) | NOT IMPLEMENTED (documented) | Needs QNX credential APIs on target |
| Actuator driver / target telemetry / recovery service / physical E-stop | NOT IMPLEMENTED | By design (prototype) |
| Python reproducibility (F-07) | PASS | `requirements.lock` + fresh-venv install/test |
| Mock/target parity (F-06) | Documented divergence | Matrix in `safety-model.md`; behavior unchanged |
| mypy gate | NOT VERIFIED | Blocked by host policy in prior audit; not re-run |

## C. Security findings

- Secret scan: working tree + all reachable history (pattern-based,
  `scripts/secret_scan.py --history`): **no high-confidence findings**.
  Only `.env.example` (placeholders) has ever been tracked among env files;
  no private-key/token patterns at any commit. Limits: pattern-based (not
  gitleaks-equivalent entropy analysis); gitleaks binary unavailable locally.
  No secret values are reproduced in any report.
- Git history: 10 commits at pass start; scan covered every reachable commit.
  No rotation needed based on this scan; re-scan after credential-adjacent work.
- Authentication: host mutating endpoints now require token+timestamp+nonce
  when `SENTINELX_CONTROL_TOKEN` is set (constant-time compare). Unset =
  unauthenticated loopback dev mode (documented, startup warning).
- Transport: host↔QNX TCP remains **plaintext/unauthenticated** — top
  remaining deployment blocker. Mitigation: dedicated firewalled link,
  loopback host binding, no public exposure. Target design: TLS 1.3 + mTLS.
- Dependencies: pinned lock + `npm ci`; Dependabot configured (weekly,
  no auto-merge). Known non-failing Starlette/httpx deprecation warning.
- Third-party licenses: direct deps inventoried (MIT/BSD/Apache/ISC;
  `certifi` MPL-2.0 flagged). See `THIRD_PARTY_NOTICES.md`.

## D. Testing report (actually executed 2026-12-14)

| Command | Environment | Result | Exit |
|---|---|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | Win, Py 3.12.10, repo venv | 66 passed, 1 warning | 0 |
| Fresh venv `pip install -r requirements.txt` → `pip freeze > requirements.lock` → `pytest -q` | Clean venv, Py 3.12.10 | 66 passed | 0 |
| `.venv\Scripts\python.exe -m ruff check .` | Win | All checks passed | 0 |
| `python scripts/secret_scan.py --history` | Win | No high-confidence findings | 0 |
| `npm run build` (dashboard) | Win, Node 26.15.0, npm 11.21.3 | tsc + Vite pass, 2202 modules, built in 7.15s | 0 |
| `make -C qnx host-test HOST_CXX=g++` | WSL2 Ubuntu, g++ 15.2.0 | Pass (assert harness, exit 0) | 0 |
| `make -C qnx host-simulator` | WSL2 | 8 steps, `state=0` (NORMAL) throughout | 0 |
| `make -C qnx host-test-sanitized` | WSL2, ASan+UBSan | Pass; only pre-existing test-helper `strncpy` truncation warnings | 0 |
| `make -C qnx host-benchmark` | WSL2, -O2 host | msg p50/p95/p99 = 1793/2846/3837 ns; cmd-validation p99 = 2024 ns; 10000/10000 unsafe rejected; watchdog observed 1999.191 ms (configured 2000 ms) — **host-only, not QNX** | 0 |
| `make -C qnx qnx` (config gate) | WSL2, no SDP | Refuses without `QNX_VARIANT/QNX_VARIANT_OPTION/QNX_CXXFLAGS` | expected |

Limitations: no frontend tests exist; no browser rerun; mypy not run;
GitHub CI not yet observed from this environment.

## E. QNX verification

**Not verified.** Host C++ results above measure the portable core under
GNU g++ only. No SDP 8.0 compile, IPC, scheduling, latency, QEMU, or
hardware evidence exists. F-04/F-08 code paths are host-tested with fake
gateways; target behavior is tracked in `docs/QNX_TARGET_VALIDATION_PLAN.md`
(all rows BLOCKED / NOT VERIFIED / NOT IMPLEMENTED as appropriate). No
real-time or safety claim is made.

## F. Remaining maintainer actions (manual)

1. Review this branch; merge PR #1 only after GitHub CI passes on it.
   (Push commands in the handover; `gh` is not installed here.)
2. GitHub **About**: set description/topics (suggested list in
   `docs/MAINTAINERS_GUIDE.md`).
3. Enable **Discussions** if desired; enable **Dependabot alerts**;
   enable **private vulnerability reporting** (or set a private contact);
   enable secret scanning/push protection if available.
4. **Branch protection** on `main` after CI green: require PR + CI checks +
   conversation resolution; single-maintainer-friendly (no unsatisfiable
   approval count); keep emergency access.
5. Confirm MIT **copyright holder** line; decide on `CITATION.cff` with real
   author metadata; confirm favicon/asset provenance and `certifi` note.
6. Decide mock/target parity policy (F-06) as a future reviewed change.
7. Publish **v0.1.0 pre-release** only after CI green + approval
   (`docs/RELEASE_CHECKLIST.md`); suggested tag `v0.1.0` (not created here).
8. QNX SDP bring-up + TLS/mTLS transport (separate effort, gated plan).

## G. Release readiness verdict

**RELEASE CANDIDATE** — for a pre-release experimental-prototype v0.1.0.

Justification: host scope is implemented and verified end-to-end on this
machine (66 tests, lint, clean-install lockfile, dashboard build, portable
C++ host tests/sanitizers, secret scan incl. history), documentation and
community infrastructure are complete, and every unverified area (QNX
target, encrypted transport, hardware) is explicitly blocked/not-implemented
rather than claimed. It is **not** RELEASE READY as a stable/production
release: GitHub CI has not yet been observed green from the remote, GitHub
settings in §F are maintainer-pending, and QNX/hardware validation does not
exist. Publish as pre-release only, per §F.7.
