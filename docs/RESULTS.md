# Historical local verification report · 8cdbb4b

This report covers the audited baseline. See the [current test report](../TEST-REPORT.md) for the remediation candidate.

Tested on Windows with CPython 3.12.10, SQLite WAL and Chrome. The demo date is 2026-12-26. No Fly resources, Box account, billing credits, external AI service or public URL were used.

| Check | Observed result |
| --- | --- |
| Pinned installation | pip check found no broken requirements |
| Python suite inside the extracted release | 29 tests passed in 32.104 s |
| First CLI import | 15 new documents, 6 changed cases |
| CLI import including proof | 1 new document, 1 changed case |
| Repeat including proof | 0 changed documents, 0 changed cases |
| Persistence | Fresh Python process read identical cases, document metadata and events |
| Browser | Chrome and Playwright against an isolated local server. Passed at 320, 390, 680, 820, 1024 and 1280 px. Overview captured at 1366 px |
| Box adapter | Simulated HTTP responses for both snapshots and failure cases. No real request |
| Deployment | Archive built and extracted locally. Bash syntax checked. No remote command executed |

[Test transcript](tests.txt) · [Overview](overview.png) · [Mobile](mobile.png) · [Reassessment and history](reassessed.png)

| Order | Initial decision | Explanation |
| --- | --- | --- |
| NA-2048 | READY · Dec 27 | Delivery Dec 17 plus 10 days |
| PP-8372 | READY · Dec 28 | Purchase Dec 7 plus 21 days |
| HS-1042 | MISSING_PROOF | Delivery evidence unlocks READY · Jan 5, 2027 |
| LS-5621 | AMBIGUOUS | Overlapping 14-day and 30-day policies |
| PP-8310 | READY · Jan 15, 2027 | November purchase qualifies for a holiday extension |
| NA-1895 | EXPIRED · Dec 16 | Delivery Dec 6 plus 10 days |

Tests cover extraction, exact money, proof completeness, dates, conflicts, uncertain identity, reactivation, malformed batches, atomic rollback, unchanged scans, versioning, fresh-process persistence, gateway boundaries, a full mock Box run, historical hash verification, read-only routes, origin checks and secret canaries.

## Scope and open checks

* The parser expects structured English lines, UTF-8 text or text PDFs up to five pages and at most 16,000 extracted characters. No OCR, untrusted upload sandbox, general receipt recognition or arbitrary policy language. Unsupported syntax rejects the transaction. Recognized uncertainty triggers review. Use trusted fictional documents only.
* One order with one product per case. Conflicting line items require review. Deadlines are calendar estimates without jurisdictional rules, intraday cutoffs or business-day adjustments. All purchases are candidates. No return intent is inferred.
* This is a single-user, operator-triggered agent. The local UI stages one known proof. Files and events persist, including retired versions. The UI shows the latest 200 events. Monitor disk use during extended operation.
* Box is restricted to reviewed file contents. Changed bytes need explicit review and updated pins. Files are downloaded on each operator scan to detect changes. No Box IDs or tokens appear in the web API.
* Real connector availability, account-specific route, response behavior, access policy and Sprite suspension remain unverified. See [the runbook](SPRITE.md). No costs, credits, extension or event qualification are guaranteed.
