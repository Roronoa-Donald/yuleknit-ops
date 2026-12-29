# YuleKnit Ops

A gloriously tacky 1994 knitted holiday sweater agent built for **Fly.io Hack-mas** that audits your Box folders and GitHub repos with **zero API keys inside the VM**.

- **Live Sprite:** https://yuleknit-ops-carmm.sprites.app
- **Stack:** pure Python 3 stdlib (zero pip dependencies), boots in under 100 ms, persists audit history across Sprite sleep/wake cycles in `~/.yuleknit/state.json`.

---

## Why I built this

Most holiday sweater demos are just loud CSS on top of a dummy button, and most security demos look like a gray spreadsheet from 2004.

**YuleKnit Ops** puts a real zero-secret **Box + GitHub workspace auditor** inside a blinking grandma-knit Fair Isle sweater UI:

1. **No Keys Under the Tree (Sprites 2 Connectors):**
   - Discovers attached Connectors dynamically via `http://sprite.internal/v1/gateway/list` (with `sprite-env connectors find` fallback).
   - Sends every Box (`GET /2.0/folders/{id}/items`, `POST /upload/files/content`, `POST /2.0/folders`, `POST /2.0/comments`) and GitHub (`GET /user/repos`, `GET /repos/{owner}/{repo}/issues`) request straight to `connector.gateway_base_url` with **no `Authorization` header**.
   - Runs a live VM environment scanner right in the dashboard proving `0 raw keys in VM env` and logs every outbound gateway call in a green CRT wiretap box.
2. **Box Vault Naughty-or-Nice Elf:**
   - Scans any Box folder for exact SHA-1 duplicates (and shows reclaimable space), leaked secret filenames (`.env`, `credentials`, `private_key`, `tokens.txt`), messy naming (`FINAL_FINAL_v7`, `Copy (2)`, `temp`), 0-byte orphan files, and heavy blobs (>25 MB).
   - Writes real **NICE / NAUGHTY / COAL** verdict stamps and full Markdown audit reports (`YuleKnit_NiceList_*.md`) straight back into Box via `/upload/files/content`.
3. **GitHub Stale-Issue Hygiene Elf:**
   - Flags unaddressed security/credential issues and 45+ day unassigned ghost issues across your recently updated repos.
4. **Tacky Sweater Controls:**
   - Hand-stitched SVG wool V-knit background + pixel Fair Isle bands (snowflakes and Fly.io balloons).
   - Twinkling holiday lights toggle, canvas snowfall tied to a 3-stage **Sweater Level** slider (`Cozy Cardigan` -> `Grandma's Attic` -> `MAX TACKY 1994`), 8-bit chiptune jingle (Web Audio API), and browser voice roast (`Read Roast Aloud`).
5. **Snowglobe Demo Mode (local preview):**
   - Outside a Fly.io Sprite, it falls back automatically to sample Box/GitHub datasets so anyone can try it locally in 5 seconds without mocking keys. Inside a Sprite with Connectors attached, it switches automatically to `LIVE ON FLY.IO SPRITE`.

---

## Run locally

Requires Python 3.10+ (no `pip install` needed):

```bash
python3 server.py
# open http://localhost:8080
```

Run the test suite (includes a mocked Sprites 2 Gateway proving zero `Authorization` headers ever leave the VM):

```bash
python3 -m unittest test_yuleknit.py -v
```

---

## Deploy on a Fly.io Sprite

1. Connect **Box** (and optionally **GitHub**) in **Fly.io Dashboard -> Sandboxes -> Connectors**.
2. Run:

```bash
bash deploy_sprite.sh yuleknit-ops YOUR_FLY_ORG
```

3. Grant your `yuleknit-ops` Sprite access to the Box + GitHub Connectors in the Fly.io Dashboard, then open your public `.sprites.app` URL and hit **Run Box Audit**, **Stamp Verdict to Box**, or **Gift-Wrap Report to Box**.
