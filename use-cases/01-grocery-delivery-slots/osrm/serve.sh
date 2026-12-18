#!/usr/bin/env bash
# Serve a built graph on localhost. Usage: osrm/serve.sh <out_dir> <port>
set -euo pipefail
IMAGE="ghcr.io/project-osrm/osrm-backend@sha256:7e2d775e5dd1f6752f679621e79dcff3b6bc37266733c771a360af9b3d652205"  # v26.6.5
docker rm -f "tq-usecase-osrm-$2" >/dev/null 2>&1 || true
docker run -d --rm --name "tq-usecase-osrm-$2" -p "$2:5000" -v "$(cd "$1" && pwd):/data" "$IMAGE" \
  osrm-routed --algorithm mld --max-table-size 10000 /data/region.osrm
