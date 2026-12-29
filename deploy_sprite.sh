#!/usr/bin/env bash
# Deploy YuleKnit Ops onto a Fly.io Sprite (Sprites 2 Connectors ready)
# Prerequisites:
#   1. Install flyctl: https://fly.io/docs/flyctl/install/
#   2. Log in: fly auth login
#   3. Attach "box" (and optionally "github") in Fly.io Dashboard -> Sprites -> Connectors
#      and grant access to the "yuleknit-ops" Sprite.

set -euo pipefail

SPRITE_NAME="${1:-yuleknit-ops}"

echo "==> 1. Creating (or reusing) Fly.io Sprite: ${SPRITE_NAME}"
fly sprites create "${SPRITE_NAME}" || true

echo "==> 2. Uploading YuleKnit Ops files into Sprite persistent disk (/home/sprite/yuleknit-ops)"
fly sprites exec -s "${SPRITE_NAME}" -- mkdir -p /home/sprite/yuleknit-ops/static

for f in connectors.py auditor.py server.py test_yuleknit.py static/index.html; do
  echo "    copying ${f}"
  fly sprites exec -s "${SPRITE_NAME}" -- bash -c "cat > /home/sprite/yuleknit-ops/${f}" < "${f}"
done

echo "==> 3. Running self-tests inside the Sprite"
fly sprites exec -s "${SPRITE_NAME}" -- bash -c "cd /home/sprite/yuleknit-ops && python3 -m unittest test_yuleknit.py"

echo "==> 4. Checking attached Sprites 2 Connectors inside the VM"
fly sprites exec -s "${SPRITE_NAME}" -- bash -c "sprite-env connectors find box || true; sprite-env connectors find github || true"

echo "==> 5. Registering persistent HTTP service on port 8080 (auto-wakes on HTTPS request)"
fly sprites exec -s "${SPRITE_NAME}" -- sprite-env services create yuleknit-ops \
  --cmd python3 \
  --args "/home/sprite/yuleknit-ops/server.py" \
  --http-port 8080 || true

echo ""
echo "Done! Open your Sprite's public HTTPS URL in the Fly.io Dashboard."
echo "Make sure Box and GitHub Connectors are attached to '${SPRITE_NAME}' in Dashboard -> Sprites -> Connectors."
