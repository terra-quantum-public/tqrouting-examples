#!/usr/bin/env bash
# Build an OSRM road graph of one region with the urban car profile.
# Usage: osrm/build.sh <region.osm.pbf> <out_dir> <speed_factor>
# The speed factor scales every speed of the profile: 1.0 for the delivery area, 0.72 for travel times.
set -euo pipefail
IMAGE="ghcr.io/project-osrm/osrm-backend@sha256:7e2d775e5dd1f6752f679621e79dcff3b6bc37266733c771a360af9b3d652205"  # v26.6.5
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$2"
OUT="$(cd "$2" && pwd)"
cp "$1" "$OUT/region.osm.pbf"
docker run --rm -e SPEED_FACTOR="$3" -v "$OUT:/data" -v "$HERE/car_urban.lua:/opt/car_urban.lua:ro" "$IMAGE" \
  osrm-extract -p /opt/car_urban.lua /data/region.osm.pbf
docker run --rm -v "$OUT:/data" "$IMAGE" osrm-partition /data/region.osrm
docker run --rm -v "$OUT:/data" "$IMAGE" osrm-customize /data/region.osrm
echo "$3" > "$OUT/SPEED_FACTOR"
