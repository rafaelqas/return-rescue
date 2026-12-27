# Return Rescue candidate verification

**Local result** — 48 Python tests passed in 36.470 s on Windows with CPython 3.12.10 in a fresh virtual environment. This includes all 29 original test methods and 19 additional regressions. The HTTP test doubles were adapted to the new transport. No Fly or Box credentials were used.

[Python transcript](docs/remediation/tests.txt) · [Browser transcript](docs/remediation/browser.txt) · [Offline CLI evidence](docs/remediation/cli-help.txt)

## Reproduce

From the repository root with Python 3.11+ and the environment activated,

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
python -m unittest discover -v
npm install --prefix .tmp --ignore-scripts --no-audit --no-fund playwright-core@1.66.1
python -m tests.browser
```

The optional UI harness needs Chrome, Node and free loopback ports 18089 and 18090. The protocol suite also uses 18091 and a temporary local port. The visual run updates candidate screenshots with new timestamps. The original audit lives outside this repository.

## What was verified

| Test family | Result and boundary |
| --- | --- |
| Agent and persistence | 18 original agent tests and six recovery tests passed. Atomic rollback on a failed first import, legacy empty DB recovery, cross-process persistence, more than 230 events, provenance, reactivation, calendar changes and multiple policy errors |
| Documents | Text-layer PDF extracted successfully in a separate process. Blank and six-page PDFs rejected. A child allocation above 384 MiB raised MemoryError on Windows. A simulated timeout verified the parent error path. No hostile PDF was needed |
| HTTP and application security | Ten original boundary tests and nine additional protocol tests passed. Direct loopback HTTP, empty and nonempty chunked POST rejection, HEAD, Allow, cache policy, Host allowlist, quotas, secret canaries, status normalization and bounded redirect behavior |
| Load sample | 18 of 18 concurrent GETs returned 200 with six callers and two Waitress threads. Transient queue-depth warnings were expected. No scan or change occurred. This is a local smoke test only |
| Box and lifecycle | Original snapshot test and new synthetic folder tests verified initial and proof changes, repeated scans, metadata checks, altered fictional evidence, quarantine and all 16 HTTP evidence responses. A simulated startup refusal recovered. Script tests required suspended and cold states and rejected warm fallback |
| Release | Four release tests passed. LF scripts, exact fixture pins, packaging exclusions and lifecycle simulation. Bash syntax and Node syntax checks passed. Linux x86-64 wheels resolved locally. No Linux service or provider ran |
| UI | Chrome passed at 320, 390, 680, 768, 820, 1024 and 1280 px, plus 1366 px desktop captures. Verified keyboard opening, Escape focus restoration, navigation attributes, decorative SVGs, date countdowns, filters, amount and status search, reassessment, replay, retained versions and read-only feedback |

The existing local review had 25 events. A database backup preceded the compatibility scan. Zero source documents changed and one case acquired the explicit 14 vs 30 day explanation. The next scan changed nothing. Legacy retirement navigation recovered document 16.

## Visual evidence

[Desktop](docs/overview.png) · [Mobile](docs/mobile.png) · [320 px](docs/remediation/mobile320.png) · [320 px dialog](docs/remediation/mobile-dialog.png) · [Tablet](docs/remediation/tablet.png) · [Font fallback](docs/remediation/font-fallback.png) · [Filters](docs/remediation/filters.png) · [Conflict](docs/remediation/conflict.png) · [Reassessment](docs/reassessed.png) · [Notice](docs/remediation/notice.png) · [Activity](docs/remediation/activity.png) · [Retired evidence](docs/remediation/retired.png) · [Simulated read-only view](docs/remediation/mock-readonly.png) · [Simulated read-only help](docs/remediation/mock-readonly-help.png)

## Reproducible artifacts

Use `python scripts/bundle.py` twice at the same Git HEAD and compare data/release/SHA256SUMS.txt. The runtime tarball and source ZIP are generated from committed paths. The digest file is external to avoid self-reference. Build from a trusted checkout with the same Git toolchain. Do not zip the workspace.

## Remaining verification

No live OAuth, gateway, Sprite, billing, edge routing, Linux memory enforcement, suspension, cold restoration or judge access was tested. No production availability, accessibility certification or legal conclusion is implied. Follow the [live checklist](LIVE-VALIDATION-CHECKLIST.md).
