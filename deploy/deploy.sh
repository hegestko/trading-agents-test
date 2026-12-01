#!/usr/bin/env bash
# Holt den neuesten Stand von main und startet die Container neu.
# Läuft auf dem Server: von Hand (bash deploy/deploy.sh) oder automatisch durch GitHub Actions.
# .env und data/ bleiben unberührt (stehen in .gitignore).
set -euo pipefail
cd "$(dirname "$0")/.."
echo "Deploy: $(date -u +%FT%TZ)"
git fetch --quiet origin main
git reset --hard --quiet origin/main
echo "Stand: $(git log -1 --format='%h %s')"
docker compose up -d --build --remove-orphans
docker image prune -f >/dev/null
docker compose ps
