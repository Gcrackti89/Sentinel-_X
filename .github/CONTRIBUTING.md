# Contributing to SentinelX

Thank you for your interest in contributing.

## Before you start
- Read the project README, architecture, safety model, protocol specification, and testing guide.
- Check existing issues before starting substantial work.
- For major changes, open an issue first to discuss the design.
- Never connect this prototype to physical robot actuators.

## Development setup
Follow the repository instructions in README.md and docs/installation.md.
Run backend on loopback (`--host 127.0.0.1`); see
docs/SECRETS_AND_CONFIGURATION.md before enabling token auth or touching
transport code. For exact local commands and what they prove (and do not
prove), read docs/CONTRIBUTOR_TESTING_GUIDE.md.

## Contribution workflow
1. Fork the repository.
2. Create a focused branch from `main`.
3. Make a small, reviewable change.
4. Add or update tests and documentation.
5. Run the relevant checks locally.
6. Open a pull request describing the motivation, design, tests, and limitations.

## Safety-sensitive changes
Changes affecting proposal validation, emergency-stop behavior, recovery, watchdogs, transport, QNX IPC, or actuator interfaces require:
- A clear threat/failure analysis.
- Tests for normal, boundary, malformed, stale, and unauthorized inputs.
- Explicit host-versus-QNX verification status.
- No claims of physical safety or QNX compatibility without target evidence.

Do not weaken a safety invariant to make a test pass.

## Pull request expectations
- Keep changes focused.
- Do not commit secrets, real credentials, private logs, or personal data.
- Do not add dependencies without justification.
- Include test evidence; distinguish tests actually run from tests not run.
- Do not claim target tests based on host simulation.

By contributing, you agree that your contributions are submitted under the repository's MIT License, subject to applicable law and project policy.
