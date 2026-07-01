#!/bin/bash
# pdf-to-markdown.sh - convert every *.pdf under INPUT_DIR to markdown via
# markitdown, mirroring the tree under OUTPUT_DIR (default: $INPUT_DIR/MANUAL_MD).
#
# Skips a PDF when its .md already exists and is newer than the .pdf.
# Failures in one file do not abort the run; a summary is printed at the end.
#
# Requires the project's local venv at $SCRIPT_DIR/../.venv (created with:
#   python3 -m venv .venv && .venv/bin/pip install 'markitdown[pdf]'
# )

set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VENV_MARKITDOWN="$SCRIPT_DIR/../.venv/bin/markitdown"
DEFAULT_INPUT="$SCRIPT_DIR/../nokia-docs"
DEFAULT_OUTPUT_NAME="MANUAL_MD"

INPUT_DIR=""
OUTPUT_DIR=""
FORCE=0
DRY_RUN=0

usage() {
  cat << 'EOF'
Usage: pdf-to-markdown.sh -i INPUT_DIR [-o OUTPUT_DIR] [-f] [-n] [-h]

Convert every PDF under INPUT_DIR to markdown with markitdown, mirroring the
tree under OUTPUT_DIR. Skips a PDF when its .md already exists and is newer
than the .pdf; pass -f to always convert.

Options:
  -i DIR    Input directory (searched recursively for *.pdf, case-insensitive).
  -o DIR    Output directory (default: $INPUT_DIR/MANUAL_MD).
  -f        Force overwrite even when the existing .md is newer than the .pdf.
  -n        Dry run: only list what would be converted, do not write.
  -h, --help  Show this help and exit.

Environment / paths:
  markitdown is invoked as:  <repo>/.venv/bin/markitdown
  Override or create it with: python3 -m venv .venv && .venv/bin/pip install 'markitdown[pdf]'

Exit codes: 0 success, 1 one or more conversions failed, 2 usage / setup error.
EOF
}

die() { printf 'error: %s\n' "$1" >&2; exit 2; }

# Parse args
while (( $# )); do
  case "$1" in
    -i) [[ -n ${2:-} ]] || die "-i requires a directory argument"; INPUT_DIR=$2; shift 2 ;;
    -o) [[ -n ${2:-} ]] || die "-o requires a directory argument"; OUTPUT_DIR=$2; shift 2 ;;
    -f) FORCE=1; shift ;;
    -n) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (use -h for help)" ;;
  esac
done

# Defaults
[[ -z $INPUT_DIR  ]] && INPUT_DIR=$DEFAULT_INPUT
[[ -z $OUTPUT_DIR ]] && OUTPUT_DIR="$INPUT_DIR/$DEFAULT_OUTPUT_NAME"

# Validate input
[[ -d $INPUT_DIR ]] || die "input directory not found: $INPUT_DIR"
INPUT_DIR=$(cd "$INPUT_DIR" && pwd)

# venv / markitdown check (skip for dry-run of -h help path; we're past that)
if [[ ! -x $VENV_MARKITDOWN ]]; then
  die "markitdown not found at $VENV_MARKITDOWN - create the venv first: python3 -m venv .venv && .venv/bin/pip install 'markitdown[pdf]'"
fi

# Discover PDFs (case-insensitive). Use NUL-delimited to handle spaces in paths.
mapfile -d '' PDFS < <(find "$INPUT_DIR" -type f -iname '*.pdf' -print0 | sort -z)
TOTAL=${#PDFS[@]}
if (( TOTAL == 0 )); then
  printf 'no PDFs found under %s\n' "$INPUT_DIR" >&2
  exit 0
fi

# Tracking (single-loop, not subshells, so a normal counter is fine).
FAIL_LIST=$(mktemp)
trap 'rm -f "$FAIL_LIST"' EXIT

CONVERTED=0
SKIPPED=0
FAILED=0

printf 'Input:  %s\nOutput: %s\nTotal:  %d PDF(s)\n\n' "$INPUT_DIR" "$OUTPUT_DIR" "$TOTAL" >&2

i=0
for pdf in "${PDFS[@]}"; do
  i=$((i+1))
  rel=${pdf#"$INPUT_DIR"/}
  md="$OUTPUT_DIR/${rel%.pdf}.md"

  if [[ ! $FORCE -eq 1 && -f $md && $md -nt $pdf ]]; then
    printf '[%3d/%d] [skip   ] %s\n' "$i" "$TOTAL" "$rel" >&2
    SKIPPED=$((SKIPPED+1))
    continue
  fi

  if (( DRY_RUN )); then
    printf '[%3d/%d] [dry    ] %s -> %s\n' "$i" "$TOTAL" "$rel" "${md#"$OUTPUT_DIR"/}" >&2
    CONVERTED=$((CONVERTED+1))
    continue
  fi

  printf '[%3d/%d] [convert] %s\n' "$i" "$TOTAL" "$rel" >&2
  if ! mkdir -p "$(dirname "$md")" \
       || ! "$VENV_MARKITDOWN" -- "$pdf" > "$md" 2> "$md.stderr"; then
    printf '[%3d/%d] [FAIL   ] %s\n' "$i" "$TOTAL" "$rel" >&2
    FAILED=$((FAILED+1))
    printf '%s\n' "$rel" >> "$FAIL_LIST"
    # Append stderr to FAIL_LIST, filtering pydub's harmless ffmpeg warning.
    grep -v "pydub/utils.py" "$md.stderr" >> "$FAIL_LIST" 2>/dev/null || true
    # Drop any partial .md so a re-run will retry instead of skipping a half-written file.
    rm -f "$md"
  else
    CONVERTED=$((CONVERTED+1))
  fi
  rm -f "$md.stderr"
done

printf '\nConverted: %d   Skipped: %d   Failed: %d\n' "$CONVERTED" "$SKIPPED" "$FAILED" >&2
if (( FAILED > 0 )); then
  printf 'Failures written to: %s\n' "$FAIL_LIST" >&2
  exit 1
fi
exit 0
