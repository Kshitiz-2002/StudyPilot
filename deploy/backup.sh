#!/usr/bin/env bash
# Save the database and keep the last 7 copies. They live on the same server, so they help
# after a mistake but not after losing the server. Copy them elsewhere for that.
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p backups
file="backups/studypilot-$(date +%Y%m%d-%H%M%S).dump"
# Write to a temporary name first, so a failed backup never looks like a good one.
docker compose -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > "$file.part"
mv "$file.part" "$file"

ls -1t backups/*.dump | tail -n +8 | xargs -r rm --
echo "Saved $file"
