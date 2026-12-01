#!/usr/bin/env bash
# Deploys the whole PracROC application to Docker on this machine (docker-compose.yml).
# 1. Backs up the database when its container is running (.runtime/backups/*.dump).
# 2. Builds the images, applies pending migrations and starts every container.
# 3. Waits until GET /api/v1/health/ready answers through the web front end.
#
#   scripts/deployment/deploy.sh [--skip-backup] [--timeout SECONDS]
#
# See docs/operations/deployment.md.
set -euo pipefail
# Git Bash on Windows would rewrite the container paths below.
export MSYS_NO_PATHCONV=1

skip_backup=0
timeout=300
while [ $# -gt 0 ]; do
  case "$1" in
    --skip-backup) skip_backup=1 ;;
    --timeout) timeout="$2"; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

cd "$(dirname "$0")/../.."

if [ ! -f .env ]; then
  echo "warning: .env is missing: the connector will not start without a JWT_SECRET of at least 32 characters." >&2
fi

# Published port of the web front end (PRACROC_WEB_PORT in the environment or .env).
port="${PRACROC_WEB_PORT:-}"
if [ -z "$port" ] && [ -f .env ]; then
  port="$(sed -n 's/^[[:space:]]*PRACROC_WEB_PORT[[:space:]]*=[[:space:]]*//p' .env | tail -n 1 | tr -d "\"'\r")"
fi
port="${port:-5110}"

if [ "$skip_backup" -eq 0 ]; then
  if [ -n "$(docker compose ps -q postgres)" ]; then
    name="pracroc-$(date +%Y%m%d-%H%M%S)-pre-deploy.dump"
    mkdir -p .runtime/backups
    echo "Backing up the database to .runtime/backups/$name"
    docker compose exec -T postgres pg_dump -U pracroc -d pracroc -Fc -f "/tmp/$name"
    docker compose cp "postgres:/tmp/$name" ".runtime/backups/$name"
    docker compose exec -T postgres rm -f "/tmp/$name"
  else
    echo "The database container is not running; no backup taken."
  fi
fi

echo "Building images and starting the stack"
if ! docker compose up -d --build; then
  echo "docker compose up failed. Recent logs:"
  docker compose logs --tail 60 migrate api connector relay scheduler web
  exit 1
fi

url="http://127.0.0.1:$port/api/v1/health/ready"
echo "Waiting for $url"
deadline=$(( $(date +%s) + timeout ))
ready=0
while [ "$(date +%s)" -lt "$deadline" ]; do
  if curl -fsS -o /dev/null --max-time 5 "$url"; then ready=1; break; fi
  sleep 3
done

docker compose ps
if [ "$ready" -ne 1 ]; then
  echo "Not ready after ${timeout}s. Recent logs:"
  docker compose logs --tail 60 api connector web
  exit 1
fi
echo "PracROC is up on http://localhost:$port"
