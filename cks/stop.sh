#!/usr/bin/env bash
# Stop the database container. Your data is kept for next time.
# To delete the data as well: docker compose down -v
cd "$(dirname "$0")"
[[ -x /Applications/Docker.app/Contents/Resources/bin/docker ]] && export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"
docker compose down && echo "Database stopped."
