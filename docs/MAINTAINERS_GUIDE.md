# Maintainers Guide

Operating rules for the SentinelX single-maintainer project (8 GB RAM dev
host; keep local work portable and lightweight).

## Branching and PRs

- Work on topic branches (e.g. the existing
  `docs/open-source-readiness`); never push directly to `main`.
- One concern per PR; safety/security changes need the extra evidence in
  `.github/pull_request_template.md`.
- Never force-push shared branches or rewrite history without explicit
  maintainer approval. If a secret is ever committed: rotate first, purge
  history second (with approval), see `docs/SECRETS_AND_CONFIGURATION.md`.
- PR #1 (`docs/open-source-readiness`) is the open-source readiness PR.
  Review it, let CI pass, then merge deliberately — do not create a
  duplicate readiness PR.

## GitHub settings (maintainer actions)

Do these in the repository UI (no `gh` CLI is assumed):

1. **About**: description
   “Prototype AI safety supervisor for real-time robotics with
   proposal-only agents, host simulation, and a portable C++ safety core.”
   Topics: `robotics`, `ai-safety`, `robot-safety`, `autonomous-systems`,
   `multi-agent-ai`, `fastapi`, `cpp`, `qnx`, `robotics-simulation`,
   `open-source`.
2. **Discussions**: enable if community Q&A is wanted (optional).
3. **Security**: enable Dependabot alerts; enable private vulnerability
   reporting if available (`.github/SECURITY.md` already describes it);
   add secret scanning / push protection if offered on the plan.
4. **Branch protection** on `main` (after CI has passed at least once):
   require PRs, require the CI status checks (python/dashboard/cpp-host/
   security), require conversation resolution. Do **not** require approvals
   that a single maintainer cannot satisfy; keep emergency admin access.
   Do not weaken existing protections.
5. **Releases**: publish only per `docs/RELEASE_CHECKLIST.md`, as
   pre-release, after CI green + maintainer approval.

## Dependency policy

- Python: install from `requirements.txt` for development; pin release
  environments with `requirements.lock` (regenerate in the same PR as any
  dependency change: fresh venv → `pip freeze > requirements.lock` →
  full test run). npm: commit `package-lock.json`; CI uses `npm ci`.
- Review Dependabot PRs for compatibility; never auto-merge. Watch the
  known Starlette `httpx` → `httpx2` deprecation: migrate in a dedicated
  PR, not bundled with feature work.
- New dependencies: permissive licenses only (see
  `docs/LICENSE_AND_ATTRIBUTION_REVIEW.md`); update
  `THIRD_PARTY_NOTICES.md`.

## Safety/security review bars

- Changes to supervisor, E-stop, recovery, watchdog, transport, QNX IPC, or
  auth need threat/failure analysis + boundary tests + explicit
  host-vs-QNX status. Host green ≠ target verified.
- Never weaken a safety invariant to make a test pass; fix the code or the
  test expectation with a documented reason.
- Keep control surfaces loopback-bound unless token auth is configured;
  the QNX gateway stays on a firewalled link until TLS+mTLS exists.
- Confirm the MIT copyright line before the first release; add
  `CITATION.cff` only with real author metadata.

## Local verification (maintainer machine)

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe scripts\secret_scan.py --history
Set-Location dashboard; npm run build; Set-Location ..
wsl make -C qnx host-test   # from WSL shell: make -C qnx host-test
```

See `docs/CONTRIBUTOR_TESTING_GUIDE.md` for what each step proves.
Update `docs/PROGRESS.md` and `docs/OPEN_SOURCE_READINESS_REPORT.md` when
status changes; never mark unexecuted tests as passed.
