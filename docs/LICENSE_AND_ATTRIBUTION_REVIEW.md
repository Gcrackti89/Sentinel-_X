# License and Attribution Review

Date: 2026-12-14. Reviewer: open-source hardening pass (branch
`docs/open-source-readiness`).

## Project license

- `LICENSE` contains the standard MIT License text.
- Copyright line: `Copyright (c) 2026 SentinelX contributors`.
- **Not changed by this pass.** Whether that line correctly reflects the
  actual copyright holder(s) and contribution arrangements is a maintainer
  legal confirmation (see below). Do not edit it without that confirmation.

## What was reviewed

| Area | Finding |
|---|---|
| Python dependencies (`requirements.txt`, `backend/requirements.txt`, new `requirements.lock`) | Direct deps are MIT/BSD/Apache-2.0 per package metadata (fastapi MIT, pydantic MIT, uvicorn BSD-3-Clause, websockets BSD-3-Clause, numpy multi-license BSD/0BSD/MIT/Zlib/CC0, httpx BSD-3-Clause, pytest MIT, pytest-asyncio Apache-2.0, ruff MIT). One transitive needs an explicit release-time note: `certifi` (MPL-2.0, CA bundle). Full table in `THIRD_PARTY_NOTICES.md`. |
| npm dependencies (`dashboard/package.json` + lockfile) | Direct deps MIT/ISC/Apache-2.0 (react MIT, lucide-react ISC, recharts MIT, vite MIT, typescript Apache-2.0, tailwindcss/postcss/autoprefixer/@vitejs/plugin-react/@types MIT). Transitives are in `package-lock.json`; run a license checker before redistribution. |
| C++ (`qnx/`) | No vendored third-party C++ source found; standard library + POSIX/QNX headers only. QNX runtime libraries are not redistributed by this repo. |
| Documentation/assets | Project docs are MIT project material unless noted. No third-party images identified 2026-12-14; maintainer to confirm `dashboard/public/favicon.svg` provenance. |
| Copied code | No copied third-party source files were identified in this review. **[Maintainer to confirm]** there is no generated/copied code from tutorials or AI tools with incompatible terms. |

## Attribution obligations

- MIT/BSD/ISC/Apache-2.0 dependencies require retaining their license notices
  when redistributing. `THIRD_PARTY_NOTICES.md` is the index; the
  authoritative texts ship inside each installed package.
- NumPy's bundled components carry several permissive terms (see its
  `LICENSE.txt`); retain them via the package itself, do not summarize them
  away.

## Maintainer decisions required (do not auto-resolve)

1. Confirm the MIT copyright holder line and contribution terms.
2. Confirm `certifi` MPL-2.0 handling is acceptable for intended
   distribution (file-level copyleft is normally compatible, but record the
   decision).
3. Decide whether to add `CITATION.cff`. Author names, affiliations, and DOIs
   must come from the maintainer — they were **not** invented here, so no
   citation file was created.
4. Confirm favicon/asset provenance.

## Policy for future dependencies

- Prefer permissively licensed dependencies (MIT/BSD/Apache-2.0/ISC).
- GPL/AGPL additions require an explicit maintainer decision recorded in
  `THIRD_PARTY_NOTICES.md` before merging.
- Update `THIRD_PARTY_NOTICES.md` whenever `requirements.lock` or
  `dashboard/package-lock.json` changes materially.
