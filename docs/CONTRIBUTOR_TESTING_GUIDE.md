# Contributor Testing Guide

What to run locally, and — just as important — what each result does and
does not prove. Host results never establish QNX compatibility.

## Python (host)

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

- `pytest`: unit + integration suites (agents, safety supervisor, transport
  fakes, API, auth, validation, concurrency smoke). Passing proves host
  behavior only.
- `ruff`: lint (`E,F,I,UP`). Must be clean before pushing.
- Clean-install check (after dependency changes): create a fresh venv,
  `pip install -r requirements.txt`, run the suite, then regenerate
  `requirements.lock` with `pip freeze`.

## Dashboard

```powershell
Set-Location dashboard
npm ci
npm run build
```

There is **no frontend test script** (no Vitest/Jest/Playwright in this
repo). `npm run build` = TypeScript typecheck (`tsc -b`) + Vite production
bundle. A green build proves types/bundling, not UI behavior. Browser smoke
checks are manual; if you run one, say so in the PR instead of claiming
automated coverage.

## Portable C++ core (Linux/WSL)

```bash
make -C qnx host-test            # assert harness: validator/state/supervisor/parser/robot
make -C qnx host-simulator       # in-process integration scenario (8 steps)
make -C qnx host-test-sanitized  # same harness under ASan+UBSan
make -C qnx host-benchmark       # host-only timing; NOT a QNX/WCET claim
```

These use the host `g++ -std=c++17`. They never compile QNX headers
(`sys/dispatch`, sockets listeners, `name_attach` paths). `make -C qnx qnx`
requires a real SDP 8.0 install (`QNX_VARIANT` etc.) and will refuse
otherwise — that refusal is correct behavior, not a bug to work around.

## Secret scan

```powershell
.\.venv\Scripts\python.exe scripts\secret_scan.py --history
```

Pattern-based, prints locations only (never values), exit 1 on hits.
Run before pushing anything credential-adjacent. It is not a replacement
for maintainer review or rotation if a real credential ever lands in Git.

## Auth testing

With `SENTINELX_CONTROL_TOKEN` set (16+ chars), mutating endpoints require
`X-SentinelX-Control-Token` + fresh `X-SentinelX-Timestamp-Ms` +
single-use `X-SentinelX-Nonce`. Covered by `tests/unit/test_auth.py`
(wrong token, stale timestamp, replayed nonce, WebSocket query token).
Unset token = unauthenticated loopback development; do not expose that
mode beyond loopback.

## Reporting results in PRs

State command, environment (OS, Python/Node/compiler versions), and result
for everything you ran — and list what you did **not** run. Never upgrade a
host pass into a QNX/physical-safety claim.
