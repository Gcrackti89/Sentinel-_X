# Third-Party License Review (checklist)

Canonical dependency/license summary: [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)
(repo root). Legal review notes: [`LICENSE_AND_ATTRIBUTION_REVIEW.md`](LICENSE_AND_ATTRIBUTION_REVIEW.md).

This file is the short release-time checklist. It intentionally does not
duplicate the notices table, to avoid the two copies drifting.

## Before tagging a release

- [ ] `requirements.lock` regenerated from a fresh venv; diff reviewed.
- [ ] `dashboard/package-lock.json` committed and `npm ci` verified.
- [ ] License metadata re-extracted (Python `License-Expression`,
      npm `package.json#license`); `THIRD_PARTY_NOTICES.md` updated.
- [ ] `certifi` (MPL-2.0) and NumPy bundled-component terms confirmed.
- [ ] MIT copyright line in `LICENSE` confirmed by maintainer.
- [ ] No GPL/AGPL dependency added without recorded maintainer decision.
- [ ] Asset provenance (`favicon.svg`, docs images) confirmed.

Status at 2026-12-14: **PARTIALLY VERIFIED** — direct-dependency licenses
extracted from installed metadata; maintainer confirmations above still open.
See `docs/OPEN_SOURCE_READINESS_REPORT.md`.
