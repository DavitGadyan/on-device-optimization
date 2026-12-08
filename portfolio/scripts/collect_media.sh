#!/usr/bin/env bash
# Copy each project's demo video and first screenshot into portfolio/public/media (not committed).
set -euo pipefail
cd "$(dirname "$0")/../.."
M=portfolio/public/media; mkdir -p "$M"
cp pocketvision/demo/pocketvision-android-emulator.mp4 "$M/pocketvision.mp4"; cp pocketvision/demo/01-sample-detections.png "$M/pocketvision.png"
cp sentineledge/demo/sentineledge-dashboard.mp4 "$M/sentineledge.mp4"; cp sentineledge/demo/01-live-dashboard.png "$M/sentineledge.png"
cp edgevoice/demo/edgevoice-twin.mp4 "$M/edgevoice.mp4"; cp edgevoice/demo/01-transcript.png "$M/edgevoice.png"
for p in localpilot roboinspect aeroscan; do
  v=$(ls $p/demo/*.mp4 2>/dev/null | head -1 || true); s=$(ls $p/demo/01-*.png 2>/dev/null | head -1 || true)
  if [ -n "$v" ]; then cp "$v" "$M/$p.mp4"; fi
  if [ -n "$s" ]; then cp "$s" "$M/$p.png"; fi
done
python3 portfolio/scripts/build_data.py >/dev/null
ls "$M"
