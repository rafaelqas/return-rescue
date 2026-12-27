# Private Sprites 2 runbook

**Pending authorization.** No infrastructure command has been run. Use one approved persistent Sprites 2 instance and one isolated Box account containing only fictional files. Confirm the organization, available credit, expiration, extension status, budget and approval before spending anything. Never add a card or use another account to continue.

## 1. Build locally

Run `python scripts/bundle.py` from the repository root. It packages tracked runtime paths at HEAD into `data/return-rescue.tar.gz`, excluding databases, virtual environments, connection configuration, screenshots and Git metadata. The transfer helper refuses to overwrite an existing remote directory.

## 2. Only after explicit approval

Check the [quickstart](https://docs.fly.io/sprites/quickstart), [create flags](https://docs.fly.io/flyctl/cmd/fly_sprites_create) and [budget command](https://docs.fly.io/flyctl/cmd/fly_sprites_spend-limit_set) against the installed flyctl version. Replace ORG with the authorized organization. Skip creation for an existing appropriately configured Sprite. Keep a durable root disk and private URL authentication.

```sh
fly sprites create -o ORG return-rescue --max-cpus 1 --max-ram-gb 2 --idle-timeout 15s --no-start --skip-console --label project:return-rescue
fly sprites spend-limit set -o ORG return-rescue 0.30
fly sprites spend-limit -o ORG return-rescue
```

The CLI amount is in dollars. Confirm actual support and the displayed cap before starting. Stop if configuration or budget cannot be verified. The monthly estimate is before credits and resets at the UTC month boundary during the event. [Storage at rest is excluded](https://docs.fly.io/sprites/api/2026-12-01/sprites/get-a-sprite) and [usage reporting can lag](https://docs.fly.io/flyctl/cmd/fly_sprites_usage). US$0.30 is **not** a guarantee of total cost.

From the local repository with Python and flyctl,

```sh
python scripts/transfer.py --org ORG --sprite return-rescue
fly sprites exec -o ORG -s return-rescue -- bash -lc 'cd ~/return-rescue && bash scripts/install.sh'
```

The helper uses [fly sprites exec with piped stdin](https://docs.fly.io/flyctl/cmd/fly_sprites_exec). Installation runs offline tests after downloading pinned dependencies. No release script creates a Sprite, grants connector access or publishes a URL.

## 3. Grant Box and verify the route

* In the isolated Box account, manually place the exact 16 files from fixtures, preserving line endings. The application never uploads files. Exclude proof.txt from the initial file mapping.
* In Fly Dashboard → organization → Sprites → Connectors → Add connector → Box, use OAuth. [Fly's Box entry](https://fly.io/sprites/ecosystem/) describes the broad root_readwrite grant, including uploads. Disable Allow all sprites. Use the unique name prefix and project label together. Confirm that exactly the intended Sprite is authorized. Narrow the endpoint allowlist to the exact file content paths via the Connectors API when available.
* Verify the connector detail page's API Usage example and `sprite-env connectors find box` inside the Sprite. [The gateway](https://docs.fly.io/sprites/concepts/connectors) identifies the caller. Keep the provider token out of the Sprite, files, logs and application. Do not paste a signed URL.
* Compare the returned prefix with `http://sprite.internal/v1/gateway/box/<connection_id>`. The only appended path is [Box GET /2.0/files/{file_id}/content](https://developer.box.com/reference/get-files-id-content). If the actual catalog or path differs, stop and verify the contract. Never try speculative paths. If a redirect or temporary response reaches the client, the import fails closed. Verify gateway behavior before a live demo. Do not follow signed redirects from this app.
* Limits are 40 unique numeric file IDs, 2 MiB per file, names and SHA-256 from the 16-file reviewed manifest, text or PDF with matching MIME or binary fallback, 4 s connect, 10 s HTTP operation timeout and a 90 s elapsed check during streaming. Only identity encoding and HTTP 200 are accepted. Environment proxies are disabled. Visits never fetch from Box.

## 4. Inside the approved Sprite

Run these steps inside the Sprite. The manifest template is created once. Set the verified prefix and map each filename to its numeric file ID as a JSON string. Keep manifests outside recordings. No tokens. State lives in `~/return-rescue/data/box.sqlite`.

```sh
cd ~/return-rescue
umask 077
.venv/bin/python scripts/manifest.py
# Fill box.local.json with the verified prefix and first 15 IDs.
.venv/bin/python -m tests.live initial
bash scripts/register.sh
sprite-env service status http
```

The [registered HTTP service](https://docs.fly.io/sprites/concepts/services) launches the read-only snapshot server on port 8080 on wake. Inspect the private URL as an authorized viewer. Verify Missing proof for HS-1042. Add proof.txt to the files map, retaining all previous entries.

```sh
.venv/bin/python -m tests.live proof
.venv/bin/python -m tests.live before
```

Refresh the view. Check January 5, 2027, the new source and the change event. A repeated operator import uses `.venv/bin/python -m rescue scan --box --manifest box.local.json`. If a scan fails, the last committed snapshot stays intact.

## 5. Verify suspension and persistence

Exit interactive sessions and close browser connections. From the authorized workstation capture the [suspend](https://docs.fly.io/flyctl/cmd/fly_sprites_suspend) and [start](https://docs.fly.io/flyctl/cmd/fly_sprites_start) results along with both digest outputs.

```sh
fly sprites suspend -o ORG return-rescue
fly sprites start -o ORG return-rescue
fly sprites exec -o ORG -s return-rescue -- bash -lc 'cd ~/return-rescue && .venv/bin/python -m tests.live after'
```

The check compares the saved digest with the read-only API and disk view including linked documents and recent events. If the service is still starting, check its status and retry the one-shot check. Repeat with a cold stop and start to check disk restoration independently. Retain platform state transitions as separate evidence. A digest match alone cannot prove suspension.

## 6. Monitor and shut down

Use on-demand checks. Avoid uptime pings. Review billing, remaining credit and expiration as well as the Sprite estimate, especially across January 1 UTC. Usage reads do not wake the Sprite. Close consoles and tabs. Remove connector access in the dashboard after recording. Restore private access before stopping if the URL was ever published under separate approval.

```sh
fly sprites usage -o ORG return-rescue --start 24h
fly sprites spend-limit -o ORG return-rescue
fly sprites config update -o ORG return-rescue --url-auth sprite
fly sprites stop -o ORG return-rescue --cold
```

A [cold stop](https://docs.fly.io/flyctl/cmd/fly_sprites_stop) discards memory. Later requests can wake the Sprite. Retained files can still incur charges. Check billing again after reporting settles. Archive required sanitized evidence and obtain separate approval for permanent destruction through the dashboard. No automatic deletion or public sharing is included.
