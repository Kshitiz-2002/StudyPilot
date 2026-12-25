#!/usr/bin/env bash
# Switch to the given images. If they don't become healthy, go back to the previous ones.
# Usage: release.sh <api image> <web image>
set -euo pipefail
cd "$(dirname "$0")/.."

start() {
  export API_IMAGE="$1" WEB_IMAGE="$2"
  docker compose -f docker-compose.prod.yml up -d --no-build --wait --wait-timeout 180
}

docker pull "$1"
docker pull "$2"

if start "$1" "$2"; then
  echo "$1 $2" > current_release
  docker image prune -af --filter "until=168h" > /dev/null
  echo "Running $1"
  exit 0
fi

echo "The new version is not healthy." >&2
docker compose -f docker-compose.prod.yml logs --tail 50 migrate api >&2
if [ -f current_release ]; then
  read -r old_api old_web < current_release
  echo "Going back to $old_api" >&2
  # Database migrations are not undone, so each one must also work with the version before it.
  start "$old_api" "$old_web"
fi
exit 1
