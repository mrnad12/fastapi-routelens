# RouteLens 0.1.0 — initial release verification

## Results
- Python 3.12.16.
- 14 Python tests passed on FastAPI 0.115.14 (legacy flattened router representation).
- 16 tests passed on FastAPI 0.141.1, including 2 Playwright/Chromium browser tests.
- 14 Python tests passed on FastAPI 0.170.8 (previous reviewed source version).
- 14 Python tests passed against a clean installation of the built wheel with FastAPI 0.170.9, outside the source checkout.
- Ruff lint and formatting passed.
- Wheel and source distribution built successfully; Twine metadata / README checks passed for both.
- Fresh wheel installation, mounted dashboard HTTP response, and installed CLI export verified.
- Chromium verified filters, route search and no-result state, node selection and execution type, shared index, theme toggle, JSON download, empty app, narrow viewport, and absence of HTTP(S) requests from the standalone UI.

The 2 browser tests are opt-in, so they are skipped on the three Python-only runs. The browser was Chromium 158.0.8127.0. There were upstream pytest/Starlette deprecation warnings, no test failures. GitHub Actions passed all five Python matrix jobs on Ubuntu (Python 3.10, 3.12, and 3.14 with the configured FastAPI versions). The first browser job exposed a pytest import-path issue in the example fixture; the configuration was corrected and both browser tests passed on macOS with Chromium 161.0.8219.4. The corrected GitHub Actions run passed all six jobs, including the Chromium browser job. Windows has not been tested.

## Security scope
No introspected dependency or endpoint executes during graph extraction. Mounted dashboard access runs normal FastAPI application/authentication dependencies. The dashboard is explicitly opt-in, excluded from its own graph and OpenAPI, no-store, CSP-restricted, and has no remote assets. Do not expose it on public or production services. The standalone HTML contains route paths and callable names; share only where appropriate.

## Release status
This repository contains the 0.1.0 preview source and tests.
