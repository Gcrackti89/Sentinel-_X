# Release Checklist

For SentinelX prototype releases (e.g. v0.1.0). Nothing here authorizes
publishing by itself — maintainer approval is required (see
`docs/MAINTAINERS_GUIDE.md`).

## Before tagging

- [ ] Branch state reviewed (`git status`, intended commits only, no secrets).
- [ ] `python scripts/secret_scan.py --history` clean.
- [ ] Python: `pytest -q` + `ruff check .` pass in a fresh venv installed
      from `requirements.txt`; `requirements.lock` regenerated if deps changed.
- [ ] Dashboard: `npm ci && npm run build` pass.
- [ ] Portable C++: `make -C qnx host-test`, `host-simulator`,
      `host-test-sanitized` pass (Linux/WSL). Host results only — never
      recorded as QNX evidence.
- [ ] GitHub CI green on the PR (python, dashboard, cpp-host, security jobs).
- [ ] `CHANGELOG.md` entry written; release notes at `docs/releases/vX.Y.Z.md`
      match tested functionality (no unverified claims).
- [ ] `README.md` verification-status table still accurate.
- [ ] Third-party licenses re-checked (`THIRD_PARTY_NOTICES.md`,
      `docs/THIRD_PARTY_LICENSE_REVIEW.md`); copyright line confirmed.
- [ ] Known limitations prominent in release notes (QNX unverified,
      plaintext gateway, no actuator driver, pre-release status).

## Tagging (maintainer only, after approval)

```bash
git tag -a v0.1.0 -m "SentinelX v0.1.0 pre-release prototype"
git push origin v0.1.0
```

Create the GitHub release from the tag with the `docs/releases/v0.1.0.md`
notes, marked **pre-release**. Do not mark production/stable.

## After release

- [ ] Smoke-test the tagged tree (fresh venv + dashboard build).
- [ ] Watch Dependabot PRs; review compatibility before merging (never
      auto-merge, especially Python lockfile changes — regenerate
      `requirements.lock` in the same PR).
- [ ] Close/adjust milestone issues per actual results.
