# Third-Party Notices

SentinelX itself is MIT-licensed (see `LICENSE`). This file summarizes the
licenses of direct third-party dependencies so contributors can see what the
project builds on. It is **not** legal advice. Versions below are the versions
recorded in `requirements.lock` / `dashboard/package-lock.json` at the time of
writing (2026-12-14); re-verify before any release, because ranges in
`requirements.txt` / `dashboard/package.json` permit newer patch versions.

- License identifiers come from installed package metadata
  (`License`, `License-Expression`, classifiers, or `package.json#license`).
- Where metadata was missing, the flag **[verify]** marks the entry for
  maintainer confirmation against the upstream `LICENSE` file.
- Transitive dependencies inherit the licenses listed for the lockfiles;
  notable transcriptives are called out where their license family differs.

## Python (host runtime and test tools)

Source: `requirements.txt` -> `backend/requirements.txt`, locked in
`requirements.lock`.

| Package | Version (lock) | License (metadata) |
|---|---|---|
| fastapi | 0.168.0 | MIT |
| pydantic | 2.14.4 | MIT |
| pydantic_core (transitive) | 2.50.5 | MIT |
| starlette (transitive, via fastapi) | 1.10.0 | BSD-3-Clause |
| uvicorn | 0.56.0 | BSD-3-Clause |
| websockets | 15.0.1 | BSD-3-Clause |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (bundled components; see upstream `LICENSE.txt`) |
| httpx (test client) | 0.29.0 | BSD-3-Clause |
| pytest | 8.4.2 | MIT |
| pytest-asyncio | 1.5.0 | Apache-2.0 |
| ruff (dev tool only) | 0.17.7 | MIT |
| anyio (transitive) | 4.16.0 | MIT |
| certifi (transitive, via httpx) | 2026.11.20 | MPL-2.0 (file-level weak copyleft; ships Mozilla CA bundle) **[verify at release]** |
| click (transitive, via uvicorn) | 8.5.1 | BSD-3-Clause |

All other locked transitives (`annotated-doc`, `annotated-types`, `h11`,
`httpcore`, `idna`, `iniconfig`, `opentelemetry-api`, `packaging`, `pluggy`,
`Pygments`, `typing_extensions`, `typing-inspection`, `colorama`) are
permissively licensed (MIT/BSD/Apache families) per their package metadata;
consult each package's `LICENSE` file in the installed distribution for the
authoritative text.

## npm / dashboard

Source: `dashboard/package.json`, locked in `dashboard/package-lock.json`.
Installed versions are read from `node_modules/<pkg>/package.json`.

| Package | Installed | License (`package.json#license`) |
|---|---|---|
| react | 18.3.1 | MIT |
| react-dom | 18.3.1 | MIT |
| lucide-react | 0.468.0 | ISC |
| recharts | 3.11.3 | MIT |
| vite (dev) | 6.4.6 | MIT |
| typescript (dev) | 5.9.3 | Apache-2.0 |
| tailwindcss (dev) | 3.4.19 | MIT |
| postcss (dev) | 8.5.35 | MIT |
| autoprefixer (dev) | 10.7.1 | MIT |
| @vitejs/plugin-react (dev) | 4.7.0 | MIT |
| @types/react (dev) | 18.3.32 | MIT |
| @types/react-dom (dev) | 18.3.7 | MIT |

Transitive npm dependencies are recorded in `dashboard/package-lock.json`;
run `npm audit` and review license output (e.g. with a license checker)
before redistribution.

## C++ (`qnx/`)

The portable C++ safety core under `qnx/` uses only the C++17 standard
library and POSIX/QNX system headers. No third-party C++ source is vendored
in this repository. QNX SDP runtime libraries, when used on a real target,
are governed by their own QNX licensing; this project does not redistribute
them.

## Documentation and assets

Project documentation under `docs/` and diagrams are part of the MIT-licensed
project unless noted otherwise. `dashboard/public/favicon.svg` ships with the
dashboard sources. No third-party images were identified in the 2026-12-14
review; **[maintainer to confirm]** before release.

## Maintainer checklist

- [ ] Re-run license extraction against the final lockfiles before tagging.
- [ ] Confirm the `certifi` MPL-2.0 entry and NumPy bundled-component terms.
- [ ] Confirm the MIT copyright line in `LICENSE` (see
      `docs/LICENSE_AND_ATTRIBUTION_REVIEW.md`).
- [ ] Do not add dependencies with copyleft (GPL/AGPL) terms without an
      explicit maintainer decision recorded here.
