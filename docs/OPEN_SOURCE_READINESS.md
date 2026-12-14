# SentinelX Open-Source Readiness

Last reviewed: 2026-12-14

> **Superseded (2026-12-14 hardening pass):** see
> [`OPEN_SOURCE_READINESS_REPORT.md`](OPEN_SOURCE_READINESS_REPORT.md) for the
> current evidence-based verdict, [`OPEN_SOURCE_AUDIT.md`](OPEN_SOURCE_AUDIT.md)
> for the full audit, and [`PROGRESS.md`](PROGRESS.md) for the phase log.
> This file is retained as the original pre-hardening checklist.

## Repository status

- Visibility: Public.
- Default branch: `main`.
- License file: MIT License (existing file preserved).
- Project: Autonomous AI Safety Supervisor for Real-Time Robotics.
- This readiness work is proposed on `docs/open-source-readiness`; it must be reviewed before merging.

## Verified project scope from repository documentation

The README and test documentation describe a host development vertical slice with deterministic proposal-only agents, FastAPI REST/WebSocket services, a host-only mock supervisor, a NumPy differential-drive simulator, a React dashboard, and a portable C++ safety core.

The repository documentation explicitly states that QNX SDP 8.0, QEMU, native QNX IPC execution, target telemetry, a recovery producer, and a robot actuator driver have not been verified or supplied. SentinelX is an engineering prototype, not a safety-certified controller. Do not connect it to physical robot actuators.

The audit report dated 2026-12-13 records host test results, but these results have not been rerun by this documentation change.

## Community files added in this branch

- `.github/CONTRIBUTING.md`
- `.github/CODE_OF_CONDUCT.md`
- `.github/SECURITY.md`
- `.github/ISSUE_TEMPLATE/bug_report.md`
- `.github/ISSUE_TEMPLATE/feature_request.md`
- `.github/pull_request_template.md`
- `.github/workflows/ci.yml`

## Maintainer actions still required

1. Review the branch and merge only after CI passes.
2. Run a secret scan over the full Git history; revoke and rotate any credential that was ever committed.
3. Confirm that the MIT copyright notice correctly reflects the actual copyright holder(s) and contribution arrangements.
4. Review third-party dependency, source-code, documentation, and asset licenses.
5. Enable GitHub Discussions if community discussion is desired.
6. Enable Dependabot alerts and review dependency update pull requests.
7. Set a repository description and relevant topics in the About section.
8. Enable and test private vulnerability reporting, or document a safe private reporting contact.
9. Configure branch protection after the CI workflow has passed at least once.
10. Publish a versioned release only when the release notes match the verified project state.

## Existing security and engineering blockers

The 2026-12-13 audit report identifies an unauthenticated control plane and a plaintext, unauthenticated QNX TCP gateway. Until authentication and transport protection are implemented and verified, keep host control services bound to loopback and keep the gateway on a dedicated, firewalled link. Do not expose these interfaces to untrusted networks.

The audit also records unverified QNX target behavior, missing supervisor-reported QNX state, PID-based trust limitations, host/mock behavioral divergence, and unpinned dependency resolution. See `docs/audit-report-2026-12-13.md` for full details.

## CI workflow scope and limitations

The workflow added here runs:
- Python lint and tests.
- Dashboard dependency installation and production build.
- Portable C++ host safety tests.

It does not compile or verify QNX-specific sources and does not establish real-time performance, hardware behavior, or physical safety. A green CI run must not be represented as QNX verification or safety certification.

## Release checklist

- [ ] Secret scan and Git history review complete; any exposed key rotated.
- [ ] Third-party license review complete.
- [ ] CI workflow passes on GitHub.
- [ ] Security limitations prominently documented.
- [ ] Branch protection configured with verified checks.
- [ ] README and About metadata reviewed.
- [ ] Release notes match tested functionality.
