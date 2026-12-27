# Return Rescue remediation report

**Verdict — local candidate pending live validation.** All 27 findings were addressed individually. 18 passed the local checks with no provider gate specific to the fix, eight have local evidence and outstanding target checks, and F-02 remains blocked. No infrastructure was provisioned, no authenticated provider action was taken, no credit or budget changed and nothing was published, revoked or submitted.

The annotated tag `audit/antigravity-8cdbb4b` preserves commit `8cdbb4b`. Work is on `fix/antigravity-remediation`. See [the original file fingerprints](docs/remediation/audit.sha256) for the four external reports, three evidence files and 13 original screenshots. The candidate files are separate. The original Git history and audit folder remain intact.

[Machine-readable disposition](FINDINGS-RESOLUTION.json) · [Test evidence](TEST-REPORT.md) · [Live gates](LIVE-VALIDATION-CHECKLIST.md) · [Runbook](docs/SPRITE.md) · [Demo](docs/DEMO.md)

## Decisions requiring context

* **F-04 and F-23.** [NVD](https://nvd.nist.gov/vuln/detail/CVE-2026-156183) identifies the PDF issue through 7.4.2. The [HTTPX advisory](https://github.com/advisories/GHSA-f8mw-528c-5fc8) describes unbounded decompression. The package index offered pypdf 7.4.2 and httpx 0.29.0 as the latest releases during the review. Neither package remains a dependency. The removal also eliminates reliance on the second HTTPX advisory's precise version boundary. The worker uses PDFium and OS constraints. Only Windows limits were exercised here.
* **F-05.** [Fly's create examples](https://docs.fly.io/flyctl/cmd/fly_sprites_create) and the verified CLI help both use colon labels. The original delimiter was correct. No financial limit was raised. Monthly resets, delayed usage and excluded storage require active oversight.
* **F-06.** The CLI can accept new fictional records inside a single authorized folder. The private database cannot be exposed by the Sprite service. Only reviewed bytes are eligible for the strict demo. This keeps arbitrary new content out of the judge-facing view.
* **F-02.** The [event page](https://fly.io/hackmas/) asks for a demo and code. Organizer confirmation of the intended format, authorization and funding are still required. A private endpoint is not a public judging URL. A matching SQLite digest cannot by itself prove suspension.

## Finding register

The [JSON register](FINDINGS-RESOLUTION.json) records the regression and residual limitation for each row. Target denotes a remaining platform check.

| ID | Severity | Disposition | Change and evidence |
| --- | --- | --- | --- |
| F-01 | BLOCKER | Local pass · target pending | One manual HTTPS hop to dl.boxcloud.com with fresh identity-only request, two bounded 202 retries, stream and listing limits. [Evidence](rescue/gateway.py) |
| F-02 | BLOCKER | Blocked live | Private recording and conditional live judging paths are separate. The checklist blocks sign-off without evidence. [Evidence](LIVE-VALIDATION-CHECKLIST.md) |
| F-03 | HIGH | Local pass | Begin the transaction before schema creation. Detect absent metadata and retry the demo, preserving prior successful snapshots. [Evidence](rescue/store.py) |
| F-04 | HIGH | Local pass · target pending | Removed pypdf. Run PDFium in a separate interpreter with a 384 MiB OS limit, eight-second timeout and page/text caps. [Evidence](rescue/pdf_worker.py) |
| F-05 | HIGH | Local pass · target pending | Verified flyctl 0.5.42 colon labels and sizing flags offline. Retain the existing approved ceiling. Document delayed usage, excluded storage and UTC reset. [Evidence](docs/remediation/cli-help.txt) |
| F-06 | HIGH | Local pass · target pending | Discover one non-root folder, enforce parent, marker, type, size, listing consistency and count. Keep strict pins for serving and isolate private CLI imports. [Evidence](rescue/sources.py) |
| F-07 | HIGH | Local pass | Use a dedicated select caret and place polite, correctly pluralized feedback inside the active dialog. [Evidence](docs/remediation/filters.png) |
| F-08 | MEDIUM | Local pass | Add cursor pagination for activity and independently indexed case timelines. [Evidence](rescue/store.py) |
| F-09 | MEDIUM | Local pass | Only delivery records establish delivery. Expired decisions suppress proof requests. Restrict the local delivery action to the matching missing-proof order and merchant. [Evidence](rescue/plan.py) |
| F-10 | MEDIUM | Local pass | Expose active state, retain retirement IDs, resolve older retirement records from prior activation events and label inactive sources. [Evidence](docs/remediation/retired.png) |
| F-11 | MEDIUM | Local pass | Accumulate policy defects, require positive totals and allow common punctuation. Quarantine unreadable documents in the separate private discovery mode. [Evidence](rescue/extract.py) |
| F-12 | MEDIUM | Local pass | Stack dates below 380 px and constrain word wrapping to long values. [Evidence](docs/remediation/mobile-dialog.png) |
| F-13 | MEDIUM | Local pass | Preserve compact relative countdowns at all tested widths. [Evidence](docs/remediation/tablet.png) |
| F-14 | MEDIUM | Local pass | Use font-display swap and cache fonts and SVGs for an hour. JSON and HTML remain uncached. [Evidence](docs/remediation/font-fallback.png) |
| F-15 | MEDIUM | Local pass | Compare policy lengths and anchors, localize dates, display cross-year dates and use named source chips and static timeline rows. [Evidence](docs/remediation/conflict.png) |
| F-16 | MEDIUM | Local pass · target pending | Normalize MIME and content encoding. Report approved file label, status and sanitized reason without URLs, IDs or response bodies. [Evidence](rescue/gateway.py) |
| F-17 | MEDIUM | Local pass · target pending | Compare all active evidence responses, case histories, original hashes and SQLite integrity. Bound wake retries. Capture sanitized lifecycle transitions and reject warm fallback. [Evidence](tests/live.py) |
| F-18 | MEDIUM | Local pass | Mark active navigation, hide decorative SVGs, improve search contrast and expose atomic polite status feedback. [Evidence](web/index.html) |
| F-19 | LOW | Local pass | Support HEAD, advertise Allow on 405 and preserve Waitress chunked framing for rejection even after dechunking. [Evidence](rescue/server.py) |
| F-20 | LOW | Local pass | Record date-only changes and explicitly describe entry and exit from the deadline watch. [Evidence](rescue/store.py) |
| F-21 | LOW | Local pass | Include formatted currency and readable status in the search index. [Evidence](web/app.js) |
| F-22 | LOW | Local pass | Distinguish decision, import, retirement and date events with icons and link retired versions. [Evidence](docs/remediation/activity.png) |
| F-23 | LOW | Local pass | Removed HTTPX from runtime and tests. Standard-library raw reads reject compressed bodies with no automatic decompression. [Evidence](requirements.txt) |
| F-24 | LOW | Local pass · target pending | Normalized shell scripts on disk and retained LF attributes. Check script bytes during packaging. [Evidence](scripts/bundle.py) |
| F-25 | LOW | Local pass | Replace the duplicate mutable policies projection with a view over active versioned documents. [Evidence](rescue/store.py) |
| F-26 | LOW | Local pass | Package only explicit tracked paths into a source ZIP and runtime tarball with external SHA-256 sums. [Evidence](scripts/bundle.py) |
| F-27 | LOW | Local pass · target pending | Require exact Sprite hosts, reject foreign hosts and apply per-peer and global fixed windows alongside Waitress limits. [Evidence](rescue/server.py) |

## Sign-off boundary

The candidate can be used for an authorized private integration trial. The real service host and edge behavior, connector response shape, permissions, availability, costs, Linux resource enforcement, state transitions and judge access cannot be inferred from local mocks. Keep the original spending ceiling and stop on a failed preflight. Retain redacted platform status separately from the local transcript.
