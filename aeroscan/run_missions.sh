#!/usr/bin/env bash
# Three simulated survey flights (camera delay 0, 200, 500 ms), then scoring. PX4 SITL restarts between flights
# so every mission starts landed at home.
set -euo pipefail
cd "$(dirname "$0")/.."
DC=foundation/scripts/dc
$DC --profile aeroscan up -d aeroscan-ground
[ -f aeroscan/sim/site/reference_objects.json ] || \
  docker run --rm --network none -v "$PWD":/work -w /work edge-portfolio/aeroscan:latest python aeroscan/eval/reference.py
for delay in 0.0 0.2 0.5; do
  $DC --profile aeroscan up -d --force-recreate aeroscan-px4
  sleep 25  # PX4 + Gazebo start, EKF settles
  # `up` (not `run`) keeps the companion's fixed address, which is where PX4 sends MAVLink.
  AEROSCAN_DELAY="$delay" $DC --profile aeroscan up -d --force-recreate --no-deps aeroscan-companion
  docker wait "$($DC --profile aeroscan ps -q aeroscan-companion)" >/dev/null
  $DC --profile aeroscan logs --no-log-prefix --tail 5 aeroscan-companion
done
$DC --profile aeroscan stop aeroscan-px4
docker run --rm --network none -v "$PWD":/work -w /work edge-portfolio/aeroscan:latest python aeroscan/eval/evaluate.py
