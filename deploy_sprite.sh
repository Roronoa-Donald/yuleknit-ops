#!/usr/bin/env bash
# Deploy YuleKnit Ops onto a Fly.io Sprite (Sprites 2 Connectors ready)
# Prerequisites:
#   1. Install flyctl: curl -L https://fly.io/install.sh | sh
#   2. Log in: fly auth login
#   3. Attach "box" (and optionally "github") in Fly.io Dashboard -> Sandboxes/Sprites -> Connectors
#      and grant access to the "yuleknit-ops" Sprite.

set -euo pipefail

SPRITE_NAME="${1:-yuleknit-ops}"
SPRITE_ORG="${2:-anointy-amevor}"

echo "==> 1. Creating (or reusing) Fly.io Sprite: ${SPRITE_NAME} (org: ${SPRITE_ORG})"
fly sprites create -o "${SPRITE_ORG}" "${SPRITE_NAME}" || true

echo "==> 2. Uploading YuleKnit Ops files into Sprite persistent disk (/home/sprite/yuleknit-ops)"
fly sprites exec -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" -- mkdir -p /home/sprite/yuleknit-ops/static

for f in connectors.py auditor.py server.py test_yuleknit.py static/index.html; do
  echo "    copying ${f}"
  fly sprites exec -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" -- bash -c "cat > /home/sprite/yuleknit-ops/${f}" < "${f}"
done

echo "==> 3. Running self-tests inside the Sprite"
fly sprites exec -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" -- bash -c "cd /home/sprite/yuleknit-ops && python3 -m unittest test_yuleknit.py"

echo "==> 4. Checking attached Sprites 2 Connectors inside the VM"
fly sprites exec -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" -- bash -c "sprite-env connectors find box || true; sprite-env connectors find github || true"

echo "==> 5. Registering & starting persistent 'http' service on port 8080 (auto-wakes on HTTPS request)"
fly sprites services register -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" http \
  --port 8080 \
  --protocol http \
  --restart always \
  --cwd /home/sprite/yuleknit-ops \
  -- python3 /home/sprite/yuleknit-ops/server.py
fly sprites services start -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" http || true
sleep 2
fly sprites services status -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" http || true
fly sprites services logs -o "${SPRITE_ORG}" -s "${SPRITE_NAME}" http --no-tail || true

echo "==> 6. Exposing public HTTPS URL (so Hack-mas judges can test without Fly login)"
fly sprites config update -o "${SPRITE_ORG}" "${SPRITE_NAME}" --url-auth public
fly sprites url -o "${SPRITE_ORG}" -s "${SPRITE_NAME}"

echo ""
echo "Done! Check your Sprite's public HTTPS URL above (or in Fly.io Dashboard -> Sandboxes -> Sprites)."
echo "Make sure Box and GitHub Connectors are granted to '${SPRITE_NAME}' in Dashboard -> Sandboxes -> Connectors."
