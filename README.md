# Return Rescue
### Santa’s Reverse Logistics

Return Rescue turns fictional holiday receipts, order records, deliveries and merchant policies into a prioritized return desk. Every decision links to document versions and page excerpts. It never initiates a return, contacts a merchant or handles money.

**Private Sprite and Box run completed.** [Read the December 30 results](docs/LIVE-RESULTS.md) for the one-case change and matching snapshots after suspension and cold restart. The temporary Sprite has been removed. Judge access remains pending. See the [remediation report](REMEDIATION-REPORT.md), [test results](TEST-REPORT.md) and [live gates](LIVE-VALIDATION-CHECKLIST.md).

![Dashboard with two upcoming deadlines](docs/overview.png)

## Run locally

Use Python 3.11 or newer. Tested on Windows with Python 3.12.10. No paid APIs, database server, frontend build or JavaScript runtime are required to run the product.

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

Open [the dashboard](http://127.0.0.1:8080/). Use `--port 8090` if needed. Stop with Ctrl+C. First launch imports 15 documents. A later launch reads the saved state. Select **Add evidence → Import and reassess** to include the staged sixteenth document. **Manage evidence → Replay without proof** removes it from the active set while retaining history.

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

The [live checks](tests/live.py) are opt-in and excluded from discovery. See the deployment guide before running them.

## License

[MIT](LICENSE) for project code and original artwork. The small vendored [Lucide subset](web/lucide-LICENSE.txt) uses lucide-static 1.96.0. [DM Sans](web/dm-sans-LICENSE.txt) and [Manrope](web/manrope-LICENSE.txt) are bundled under the SIL Open Font License from Fontsource Variable 6.0.0. No third-party assets load at runtime from the network.
