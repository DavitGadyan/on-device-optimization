#!/usr/bin/env bash
# Demo footage from Pexels (Pexels licence: free to use, attribution not required, no resale as stock).
# The clips are not committed; this script downloads and transcodes them to 960x540, 10 fps H.264 (what a CCTV substream delivers).
set -euo pipefail
cd "$(dirname "$0")"
get() { # id name
  [ -f "$2.mp4" ] && return
  curl -fsSL -A "Mozilla/5.0" -o "pexels-$1.mp4" "https://www.pexels.com/download/video/$1/"
  ffmpeg -v error -y -i "pexels-$1.mp4" -vf "scale=960:-2,fps=10" -an -c:v libx264 -preset medium -crf 22 -g 10 "$2.mp4"
  rm "pexels-$1.mp4"
}
get 4281405 aisle      # https://www.pexels.com/video/men-working-in-a-warehouse-4281405/
get 6079431 workshop   # https://www.pexels.com/video/a-man-walking-inside-a-warehouse-6079431/
