# Return Rescue
**Santa’s Reverse Logistics · Fly.io Hack-mas 2026**

A receipt says December 19. The store gives you 14 days from delivery. When should you return the gift?

Return Rescue is a personal agent that organizes holiday purchases, matches evidence to store policies and prioritizes the next action. It leaves the deadline open until it can verify the delivery date. When proof arrives, it updates the plan and keeps the earlier decision available for comparison.

[Watch the 59-second local replay and archived Sprite results (MP4)](docs/demo/return-rescue.mp4) · [See the verified results](docs/LIVE-RESULTS.md) · [Follow the evidence](docs/SHOWCASE.md) · [Run the local demo](#run-locally)

![Private Sprite dashboard with a Box snapshot, six fictional purchases and two approaching deadlines](docs/promo/box-initial.png)

## What happened on the Sprite

On December 30, 2026, a private Fly Sprite read 15 fictional documents through the **official Box connector**. We fixed the review date at December 26 so the holiday deadlines are reproducible.

| Order HS-1042 · Ceramic Mug Set | First scan | After one new document |
| --- | --- | --- |
| Documents in Box | 15 | 16 |
| Verified delivery | Unknown | December 22, 2026 |
| Decision | MISSING_PROOF | READY |
| Estimated return deadline | Unknown | January 5, 2027 |
| Further changes on an identical scan | 0 | 0 |

The operator added [proof.txt](fixtures/proof.txt) to the same Box folder. The agent verified the merchant and order against the [receipt](fixtures/HS-1042.txt) and applied the [14-day policy](fixtures/hearth-14.txt). It changed **one of six cases**. The camera stayed under review because two policies disagreed. Each decision links to versioned evidence, a source excerpt and a file hash.

We removed the Sprite’s access to Box and compared the saved review before suspension, after resuming and after a cold restart. The SHA-256 matched on all three checks, including the 16 evidence responses and six case histories. [Inspect the lifecycle log](docs/demo/lifecycle.jsonl).

A dedicated Box account held only fictional data. Box required read and write permission for downloads. The agent used GET requests restricted to approved folder and file paths. A person uploaded the fixtures separately. The agent never returns a purchase, messages a store or moves money.

Fly’s partial usage report recorded 22.86 CPU seconds and 0.0356 GiB-hours of memory. We deleted the sole Sprite after recording and verified that no Sprite retained connector access. The [presentation](docs/index.html) lets you compare the two real captures offline. Download the repository and open `docs/index.html` in a browser. The recording and presentation do not contact Box.

## Run locally

The replay uses bundled fixtures and a separate SQLite database. It requires no Fly or Box account. Use Python 3.11 or newer. Tested on Windows with Python 3.12.10. No paid APIs, database server, frontend build or JavaScript runtime are required to run the product.

From the repository root in PowerShell,

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m rescue
```

On Linux or macOS,

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m rescue
```

After startup, open `http://127.0.0.1:8080/` in your browser. Use `--port 8090` if needed. Stop with Ctrl+C. First launch imports 15 documents. A later launch reads the saved state. Select **Add evidence → Import and reassess** to include the staged sixteenth document. **Manage evidence → Replay without proof** removes it from the active set while retaining history.

[One-minute case study](docs/SHOWCASE.md) · [Demo script](docs/DEMO.md) · [Private deployment and Box checks](docs/SPRITE.md) · [Results and limitations](TEST-REPORT.md) · [Mobile preview](docs/mobile.png) · [Reassessment](docs/reassessed.png)

## Operator commands

Examples below assume an activated virtual environment. Each scan supplies the **complete current set**. A previously active document omitted from a successful scan is retired. An empty or invalid snapshot fails closed. In the optional private folder mode only, an unreadable document is quarantined and excluded when at least one readable document remains.

```sh
python -m rescue scan
python -m rescue scan --proof
python -m rescue status
python -m rescue scan --proof --as-of 2026-12-28
python -m rescue serve --port 8090
```

The fixed review date defaults to December 26, 2026 so judges can reproduce a holiday timeline. Set `--as-of YYYY-MM-DD` during each scan to advance it. Only explicit scans and the two local demo actions run the agent. No scheduled polling, external callbacks or keepalives. Event timestamps use actual UTC. A saved review keeps its date until the next scan.

## How the agent works

The agent processes structured text and text-bearing PDFs. It does not perform OCR or infer policies from arbitrary prose. Collection is operator-triggered. The source relists the folder and retrieves the approved files on each scan. Extraction and database updates are incremental.

1. A source in [sources.py](rescue/sources.py) yields bounded bytes and stable names. Local fixtures and Box use different databases. The local scenario reserves `fixtures/proof.txt` for the second scan.
2. [store.py](rescue/store.py) identifies changes by filename and SHA-256. It skips unchanged files, restores matching archived versions, and retains the original bytes of each distinct version. SQLite uses WAL, foreign keys and a single immediate transaction per snapshot. Read requests open their own read-only transaction.
3. [extract.py](rescue/extract.py) classifies the heading and parses structured lines. Evidence contains a versioned document key, extracted value, field, source page and line. The document stores its hash, filename and original. PDFium runs in a separate constrained process (five pages, 16,000 characters, 384 MiB, eight seconds). Neither pypdf nor HTTPX is needed. Use a fresh virtual environment when updating. See [the receipt](fixtures/HS-1042.txt), [policy](fixtures/hearth-14.txt), [PDF generator](scripts/pdf_fixture.py) and [new proof](fixtures/proof.txt).
4. [plan.py](rescue/plan.py) groups by exact merchant ID and order, checks agreement and purchase-date validity, and refuses to resolve overlapping terms by name. Dates are ISO calendar dates. Day zero is purchase or delivery. The deadline is inclusive. A qualifying holiday window extends the standard date only if later. Amounts are parsed through Decimal and stored as integer hundredths for USD, BRL, EUR or GBP.
5. The planner reevaluates all active cases, including date-only changes. It writes updated decisions, linked evidence IDs and human-readable reasons only when the decision changes. Priorities put confirmed windows closing in 0–3 days first, followed by evidence gaps, reviews, other ready cases and expired windows.

| State | Meaning |
| --- | --- |
| READY | Required records are present and the estimated window is open |
| MISSING_PROOF | The rule is known but required proof is absent. A missing delivery can prevent calculation |
| AMBIGUOUS | Identity, dates, policy selection or an exception needs review |
| EXPIRED | A verified calculation puts the review after the deadline. Check for other terms |

These are planning estimates. The merchant decides eligibility. There is no legal advice or promise of acceptance.

## API and boundaries

| Route | Response |
| --- | --- |
| GET / | Local static application and assets |
| GET /health | Process liveness |
| GET /api/cases | Prioritized purchases, decisions, current documents and latest 200 events |
| GET /api/evidence/{integer} | Version, active flag, hash and field excerpts |
| GET /api/events | Paginated activity |
| GET /api/cases/{id}/events | Paginated decision history with version labels |

GET resources also accept HEAD. Continue an event page with `?before=<next>`. JSON stays uncached, while fonts and SVGs are cacheable for one hour.

Local interactive mode only accepts same-origin, loopback, header-checked empty POSTs for including or excluding the single staged proof. The read-only service rejects all POSTs. No file browser, URL proxy, arbitrary uploads, raw download, admin API or public scan trigger exists. The service bound to all interfaces requires a Box snapshot and checks historical hashes against [approved.json](rescue/approved.json). The Box operator can discover up to 40 files in one authorized folder. The strict service accepts reviewed hashes only. The CLI-only private discovery option uses a separate database. Keep the Sprite URL private. Use only the supplied fictional data.

## Tests

```sh
python -m pip check
python -m unittest discover -v
```

The optional browser test requires Chrome and Node.js. It starts a temporary local server on port 18089, uses a separate database and regenerates the screenshots in docs.

```sh
npm install --prefix .tmp --ignore-scripts --no-audit --no-fund playwright-core@1.66.1
python -m tests.browser
```

Build a reproducible release in a Git checkout with `python scripts/bundle.py`. Use only the two archives under data/release with their matching SHA256SUMS.txt. The source ZIP can run without Git. To rebuild at the same commit use the Git checkout.

All 48 local tests passed on Windows. These include simulated gateway responses. The separate [private run](docs/LIVE-RESULTS.md) used real Box documents on Linux. The full suite was not repeated there.

The [live checks](tests/live.py) are opt-in and excluded from discovery. See the deployment guide before running them.

## Verification history

The [remediation report](REMEDIATION-REPORT.md), [findings](FINDINGS-RESOLUTION.json) and [local test report](TEST-REPORT.md) describe the pre-deployment candidate. The [December 30 session](docs/LIVE-RESULTS.md) records subsequent live results and remaining limits. The [checklist](LIVE-VALIDATION-CHECKLIST.md) is a reusable worksheet.

## License

[MIT](LICENSE) for project code and original artwork. The small vendored [Lucide subset](web/lucide-LICENSE.txt) uses lucide-static 1.96.0. [DM Sans](web/dm-sans-LICENSE.txt) and [Manrope](web/manrope-LICENSE.txt) are bundled under the SIL Open Font License from Fontsource Variable 6.0.0. No third-party assets load at runtime from the network.


Runtime dependencies are installed separately. Waitress 3.0.2 uses ZPL 2.1. The pypdfium2 5.16.1 distribution lists BSD-3-Clause, Apache-2.0 and dependency-specific licenses. Their binaries are not included. See the [presentation credits](docs/demo/credits.txt) for bundled artwork, icons and font notices.
