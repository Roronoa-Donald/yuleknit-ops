# YuleKnit Ops

**An absurdly tacky knitted holiday sweater agent for Fly.io Hack-mas that actually audits your Box folders and GitHub repos with zero API keys inside the VM.**

Built specifically for **Fly.io Sprites 2 Connectors** (zero dependencies, pure Python 3 standard library, boots in under 100 ms, survives Sprite sleep/wake cycles via persistent disk).

---

## Why this exists

Most "holiday sweater" demos are pretty CSS on top of a fake button. Most security demos look like a gray spreadsheet from 2004.

**YuleKnit Ops** puts a real zero-secret **Box + GitHub workspace auditor** inside a blinking 1994 grandma-knit Fair Isle sweater UI:

1. **No Keys Under the Tree (Sprites 2 Connectors Proof):**
   - Discovers attached Connectors dynamically from `http://sprite.internal/v1/gateway/list` (with `sprite-env connectors find` fallback).
   - Sends every Box (`GET /2.0/folders/{id}/items`, `POST /2.0/folders`, `POST /2.0/comments`, `POST /api/2.0/files/content`) and GitHub (`GET /user/repos`, `GET /repos/{owner}/{repo}/issues`) call directly to `connector.gateway_base_url` with **no `Authorization` header**.
   - Runs a live VM environment scanner right in the UI proving `0 raw keys in VM env` and logs every outbound gateway call in a retro green CRT wiretap panel.
2. **Box Vault Naughty-or-Nice Elf (Box Partner Integration):**
   - Scans any Box folder for exact SHA-1 duplicates (calculates reclaimable space), leaked secret filenames (`.env`, `credentials`, `private_key`, `tokens.txt`), chaotic naming (`FINAL_FINAL_v7`, `Copy (2)`, `temp`), 0-byte orphan files, and heavy blobs (>25 MB).
   - Stamps actionable **NICE / NAUGHTY / COAL** verdicts directly onto files via `POST /2.0/comments` or wraps a clean Markdown audit report (`YuleKnit_NiceList_*.md`) and creates `YuleKnit_Nice_Archive` via `POST /2.0/folders`.
3. **GitHub Stale-Issue Hygiene Elf:**
   - Flags unaddressed security/credential issues and 45+ day unassigned ghost issues across your repos.
4. **Gloriously Tacky Sweater Controls:**
   - Pure SVG hand-stitched wool V-knit background and pixel Fair Isle bands (snowflakes + Fly.io hot air balloons).
   - Twinkling holiday bulbs toggle, snowfall canvas tied to a 3-stage **Sweater Level** slider (`Cozy Cardigan` -> `Grandma's Attic` -> `MAX TACKY 1994`), optional 8-bit chiptune jingle synthesizer (Web Audio API), and browser voice roast (`Read Roast Aloud`).
5. **Snowglobe Demo Mode (local & zero-setup preview):**
   - Outside a Fly.io Sprite, the app automatically falls back to realistic sample Box/GitHub datasets so anyone can test it locally in 5 seconds without mocking secrets. Inside a Sprite with Connectors attached, it switches automatically to `LIVE ON FLY.IO SPRITE`.

---

## Quick Start (Local)

Requires Python 3.10+ (zero `pip install` needed).

```bash
python server.py
# Open http://localhost:8080
```

Run the test suite (includes a mocked Sprites 2 Gateway proving zero `Authorization` headers leave the VM):

```bash
python -m unittest test_yuleknit.py -v
```

---

## Deploy to a Fly.io Sprite (3 minutes)

1. Attach **Box** (and optionally **GitHub**) in **Fly.io Dashboard -> Sprites -> Connectors**.
2. Run:

```bash
bash deploy_sprite.sh yuleknit-ops
```

3. Grant the `yuleknit-ops` Sprite access to your Box + GitHub Connectors in the Fly.io Dashboard.
4. Open your Sprite's public HTTPS URL and click **Run Box Audit**, **Stamp Box Comment**, or **Gift-Wrap Report to Box**. Audit history persists across Sprite sleep/wake cycles in `~/.yuleknit/state.json`.

---

## Ready-to-Paste Hack-mas Submission Copy

### Google Form (`https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform`)

- **Project name:** `YuleKnit Ops`
- **One-line pitch:** A blinking 1994 knitted holiday sweater agent running on a Fly.io Sprite that audits Box folders (duplicates, leaked `.env`/key files, naming chaos) and GitHub issues through Sprites 2 Connectors with zero raw API keys inside the VM.
- **Connectors used:** `Box` (primary read + write via `/2.0/folders/{id}/items`, `/2.0/folders`, `/2.0/comments`) and `GitHub` (`/user/repos`, `/issues`).
- **Prize tracks targeted:** The Ugliest Sweater Award, Box Partner Prize, Grand Prize.

### Demo Post for X / Bluesky / LinkedIn (tag `@flydotio`)

> Built **YuleKnit Ops** for @flydotio Hack-mas: a blinking 1994 knitted holiday sweater running on a Fly.io Sprite that puts your Box folders and GitHub repos on Santa's Naughty-or-Nice list.
>
> The trick: it connects to Box and GitHub strictly through Sprites 2 Connectors (`http://sprite.internal/v1/gateway/list`), so there are literally 0 API keys anywhere in the VM. It flags duplicate files, leaked `.env` files, and stale security issues, then stamps verdicts back into Box.
>
> Sweater slider goes all the way up to "MAX TACKY 1994" with an optional 8-bit jingle.
> Live Sprite: [PASTE_YOUR_SPRITE_URL]
> Code: https://github.com/Roronoa-Donald/yuleknit-ops
