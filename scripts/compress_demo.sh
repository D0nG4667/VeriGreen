#!/usr/bin/env bash
set -euo pipefail

# Two-pass FFmpeg encoder locking VeriGreen demo video strictly under 10 MB (10,000,000 bytes).
# Usage: ./scripts/compress_demo.sh <input_video> [output_video]

usage() {
  cat <<'EOF'
Usage: scripts/compress_demo.sh <input_video> [output_video]

Compresses a recorded demo video using two-pass H.264 + AAC so the output file
stays strictly under 10 MB (9.5 MiB target budget with byte-size verification).
EOF
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 1
fi

INPUT_VIDEO="$1"
OUTPUT_VIDEO="${2:-reports/VeriGreen_Demo_Under10MB.mp4}"
MAX_BYTES=10000000
TARGET_TOTAL_BITS=$((9200000 * 8))
AUDIO_BITRATE_BPS=96000

if [[ ! -f "${INPUT_VIDEO}" ]]; then
  echo "ERROR: Input file not found: ${INPUT_VIDEO}" >&2
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "ERROR: ffmpeg and ffprobe must be installed and available on PATH." >&2
  exit 1
fi

DURATION_INT="$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${INPUT_VIDEO}" | awk '{printf "%d", ($1 > 1 ? $1 + 0.5 : 1)}')"
VIDEO_BITRATE_BPS=$((TARGET_TOTAL_BITS / DURATION_INT - AUDIO_BITRATE_BPS))
if [[ "${VIDEO_BITRATE_BPS}" -lt 250000 ]]; then
  VIDEO_BITRATE_BPS=250000
fi

mkdir -p "$(dirname "${OUTPUT_VIDEO}")"
PASSLOG_PREFIX="$(mktemp -u)"
trap 'rm -f "${PASSLOG_PREFIX}"*.log "${PASSLOG_PREFIX}"*.mbtree' EXIT

ffmpeg -y -i "${INPUT_VIDEO}" \
  -vf "scale='min(1280,iw)':-2" \
  -c:v libx264 -preset slow -b:v "${VIDEO_BITRATE_BPS}" -pass 1 -passlogfile "${PASSLOG_PREFIX}" \
  -an -f mp4 /dev/null

ffmpeg -y -i "${INPUT_VIDEO}" \
  -vf "scale='min(1280,iw)':-2" \
  -c:v libx264 -preset slow -b:v "${VIDEO_BITRATE_BPS}" -pass 2 -passlogfile "${PASSLOG_PREFIX}" \
  -c:a aac -b:a "${AUDIO_BITRATE_BPS}" -movflags +faststart "${OUTPUT_VIDEO}"

ACTUAL_BYTES="$(wc -c < "${OUTPUT_VIDEO}")"
if [[ "${ACTUAL_BYTES}" -ge "${MAX_BYTES}" ]]; then
  echo "ERROR: Output size ${ACTUAL_BYTES} bytes exceeds 10 MB limit (${MAX_BYTES})." >&2
  exit 1
fi

echo "SUCCESS: ${OUTPUT_VIDEO} (${ACTUAL_BYTES} bytes, strictly < ${MAX_BYTES} bytes)."
