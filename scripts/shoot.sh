#!/usr/bin/env bash
# Build (optional), render fixed views, stitch a contact sheet.
#
#   ./shoot.sh --build build.py --out renders
#   ./shoot.sh --blend model.blend --out renders --views front,three_quarter,right --studio
#
# Every other flag is forwarded to render_views.py (--views, --res, --aspect,
# --studio, --ground, --bg, --ortho, --frame, --margin, --lens, --name...).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

find_blender() {
  if [[ -n "${BLENDER:-}" && -x "${BLENDER}" ]]; then echo "$BLENDER"; return; fi
  if [[ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]]; then
    echo "/Applications/Blender.app/Contents/MacOS/Blender"; return
  fi
  command -v blender || true
}
BLENDER_BIN="$(find_blender)"
if [[ -z "$BLENDER_BIN" ]]; then
  echo "Blender not found. Set BLENDER=/path/to/blender." >&2
  exit 1
fi

blend=""
out="renders"
passthrough=()
args=("$@")
i=0
while [[ $i -lt ${#args[@]} ]]; do
  case "${args[$i]}" in
    --blend) blend="${args[$((i+1))]:-}"; i=$((i+2)) ;;
    --out) out="${args[$((i+1))]:-renders}"; passthrough+=("--out" "$out"); i=$((i+2)) ;;
    *) passthrough+=("${args[$i]}"); i=$((i+1)) ;;
  esac
done

if [[ -n "$blend" ]]; then
  cmd=("$BLENDER_BIN" -b "$blend")
else
  cmd=("$BLENDER_BIN" -b --factory-startup)
  passthrough+=("--fresh")
fi
cmd+=(--python-exit-code 1 -P "$HERE/render_views.py" -- "${passthrough[@]}")

echo "[shoot] $BLENDER_BIN"
"${cmd[@]}"

if [[ -f "$out/manifest.json" ]] && [[ ! " ${passthrough[*]} " =~ " --no-sheet " ]]; then
  orbit_frames="$(python3 -c 'import json, sys; print(json.load(sys.stdin)["orbit"])' < "$out/manifest.json")"
  if [[ "$orbit_frames" -le 0 ]]; then
    python3 "$HERE/contact_sheet.py" "$out"
  elif command -v ffmpeg >/dev/null 2>&1; then
    ffmpeg -y -loglevel error -framerate 24 -i "$out/frames/frame_%03d.png" \
      -frames:v "$orbit_frames" -c:v libx264 -pix_fmt yuv420p -crf 18 \
      -movflags +faststart "$out/orbit.mp4"
    echo "[shoot] video: $out/orbit.mp4"
  else
    echo "[shoot] FFmpeg not found. Frames are available in $out/frames." >&2
  fi
fi
