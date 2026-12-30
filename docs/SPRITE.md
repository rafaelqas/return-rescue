# Private Sprites 2 runbook

**Historical procedure for future authorized sessions.** See the [verified private run](LIVE-RESULTS.md). All commands below that contact a provider are for a subsequent authorized session. Do not run them until one free, persistent Sprite and the isolated fictional Box account are approved. Never add a card, use another account, increase a spending limit, publish or revoke access as part of this procedure.

## Local preflight

Use a clean checkout. Run `python scripts/bundle.py` at a committed HEAD. The two archives and SHA256SUMS.txt go in data/release. The transfer tool checks the runtime archive against its local digest before sending and refuses to overwrite an existing remote directory. Verify hashes independently against the trusted release record. Never upload a raw workspace.

The [local CLI evidence](remediation/cli-help.txt) comes from flyctl 0.5.42 on Windows, help only. With the installed client, repeat `fly sprites create --help` and check the relevant subcommands. The [create reference](https://docs.fly.io/flyctl/cmd/fly_sprites_create) and local help both show colon labels such as `env:dev`. Do not substitute environment variable syntax for a label. Use the same exact label in the connector policy. If target help differs, pause for verification.

## Approved setup only

Use ORG as a placeholder throughout. Prefer an already approved instance. For a newly authorized Sprite the [creation flags](https://docs.fly.io/flyctl/cmd/fly_sprites_create) are as follows.

```sh
fly sprites create -o ORG return-rescue --max-cpus 1 --max-ram-gb 2 --idle-timeout 15s --no-start --skip-console --label project:return-rescue
fly sprites status -o ORG return-rescue
fly sprites spend-limit -o ORG return-rescue
```

Verify Sprites 2, durable disk, 1 vCPU, 2 GiB, 15s idle, automatic idling, exact label, private URL and the assigned hostname. No keep-awake leases. For a new instance with an expressly approved US$0.30 ceiling and **no existing lower cap**, the [CLI dollar syntax](https://docs.fly.io/flyctl/cmd/fly_sprites_spend-limit_set) is `fly sprites spend-limit set -o ORG return-rescue 0.30`. Preserve any lower limit. Confirm via spend-limit again before starting. If limit support, budget or credit coverage is uncertain, stop.

[Monthly usage before credits excludes storage at rest](https://docs.fly.io/sprites/api/2026-12-01/sprites/get-a-sprite). [Accounting is delayed](https://docs.fly.io/flyctl/cmd/fly_sprites_usage). January 1 UTC starts another monthly period. US$0.30 cannot guarantee total cost, judging availability or funding after credit expiry. Do not rely on the requested extension until confirmed.

From the authorized workstation, using [exec with piped stdin](https://docs.fly.io/flyctl/cmd/fly_sprites_exec),

```sh
python scripts/transfer.py --org ORG --sprite return-rescue --authorized
fly sprites exec -o ORG -s return-rescue -- bash -lc 'cd ~/return-rescue && bash scripts/install.sh'
```

Installation downloads pinned dependencies and runs the local suite. Confirm that the isolated PDF worker passes on the actual Linux image. No automated provisioning or URL change occurs.

## Official Box contract

1. Put the initial 15 exact fixtures, excluding proof.txt, in a dedicated non-root folder in a fictional-only account. Keep file names, binary content and line endings unchanged. An authorized operator supplies data through Box. This app never writes to Box.
2. In Fly Dashboard → organization → Sprites → Connectors → Box, authorize OAuth. [Fly's catalog](https://fly.io/sprites/ecosystem/) describes the broad root_readwrite grant. Disable Allow all sprites. Combine a unique name prefix with the exact project label and verify only one authorized Sprite. Restrict provider paths via the [Connectors API](https://docs.fly.io/sprites/concepts/connectors) to the exact folder items path and exact approved content paths where available. Fly documents exact paths or trailing wildcards only. Never assume an interior wildcard or path filter limits HTTP methods. For a newly introduced file, extend an exact path policy only with authorization. Do not silently widen access if discovery is denied.
3. Compare the API Usage example and `sprite-env connectors find box` inside the approved Sprite with `http://sprite.internal/v1/gateway/box/<connection_id>`. Only the internal prefix and numeric folder ID go in box.local.json. No OAuth tokens, personal data or signed URLs. Stop on a contract mismatch.
4. [Folder listing](https://developer.box.com/reference/get-folders-id-items) uses marker pagination with a 41-entry overflow sentinel and explicit fields. Maximum 40 direct files. Reject continuation, duplicates, non-files, wrong parents, invalid names, missing hashes or oversized files. Relist before commit. The [content endpoint](https://developer.box.com/reference/get-files-id-content) is GET /2.0/files/{id}/content. A [temporary download](https://developer.box.com/guides/downloads/file) may yield one signed HTTPS redirect to dl.boxcloud.com. Only a fresh connection with identity encoding is used. There is no cookie store, proxy inheritance, redirect recursion or authorization forwarding. A 202 permits two retries with a delay of at most five seconds each. Longer or invalid waits fail the scan. No response body from an intermediate or failed request is consumed.
5. Limits include 2 MiB per file, 128 KiB listings, identity only, 4 s connect, 10 s socket operation and a 90 s monotonic budget checked throughout collection. OS resolution and individual blocking calls can outlast a budget check. SHA-1 verifies consistency with Box metadata only. The demo also checks all files against the reviewed SHA-256 pins, including historical bytes at service startup.

## Operator steps inside the Sprite

```sh
cd ~/return-rescue
umask 077
.venv/bin/python scripts/manifest.py
# Fill the prefix and folder string in box.local.json privately.
.venv/bin/python -m tests.live initial
bash scripts/register.sh ASSIGNED-HOST.sprites.app
sprite-env service status http
```

Replace the example hostname with the exact lowercase host from Sprite status, without scheme or path. A second exact service host can be passed as another argument. Check for an existing http service before registration as registration replaces that service. The [private endpoint](https://docs.fly.io/sprites/concepts/services) serves the saved Box review on port 8080. Inspect Missing proof for HS-1042. Supply proof.txt to the same folder via Box, allow its exact path if necessary and run

```sh
.venv/bin/python -m tests.live proof
```

Both phases repeat the scan to check idempotence. The proof phase requires exactly one changed case and one changed document. Refresh view. Verify January 5, 2027, proof.txt and the transition. The normal repeat command is `.venv/bin/python -m rescue scan --box --manifest box.local.json`. Legacy explicit file mappings remain supported.

**Separate private research mode.** For other schema-valid fictional documents in an authorized dedicated folder, use `scan --box --manifest box.local.json --private-folder` and `status --box --private-folder` with the same Python module prefix. This mode stores versions separately in data/box-private.sqlite and cannot be served. Unreadable documents are quarantined in that database and excluded from decisions. Review exclusions before relying on any result. Strict mode always rejects the entire invalid batch.

## Persistence and judging

Close shells and browser connections. On the authorized workstation only, use `python scripts/lifecycle.py --org ORG --sprite return-rescue --authorized`. It captures the baseline, observes running, requests [suspension](https://docs.fly.io/flyctl/cmd/fly_sprites_suspend), requires suspended, starts and requires running, verifies the digest, then performs [cold stop](https://docs.fly.io/flyctl/cmd/fly_sprites_stop), verifies cold, starts and verifies running and the digest again. A warm fallback fails. Inspect data/lifecycle-*.jsonl for the complete sequence. The helper saves only times, states and digests. It does not publish, change budgets or change grants. See [live gates](../LIVE-VALIDATION-CHECKLIST.md) for evidence requirements.

The default candidate stays private. Prepare a short sanitized recording for judges. Confirm acceptance of a recording with the organizer before relying on it. The [event page](https://fly.io/hackmas/) asks for code, demo and description. If live access is required, a private URL alone is insufficient. Require separate approval, funding throughout judging, a read-only reviewed snapshot, an isolation review of connector access and edge protections, a defined window and a tested rollback before any publication. No publication or access revocation is included.

Monitor manually with `fly sprites usage -o ORG return-rescue --start 24h` and `fly sprites spend-limit -o ORG return-rescue`. Inspect the billing dashboard and actual dates of credit coverage. Shared edge peers can share the app's 150 requests/minute quota. A 600 requests/minute global ceiling, short connection limits and static caching do not prevent wakes or cap bills. Close sessions after validation. With shutdown authorization use `fly sprites stop -o ORG return-rescue --cold`. Confirm status, storage and delayed billing. Keep the URL private. Later requests can wake the instance. Destruction and changes to grants require separate decisions.
