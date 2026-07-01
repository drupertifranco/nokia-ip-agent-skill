#!/bin/bash
# find-topic.sh - search the converted Nokia PDF corpus for a keyword and
# return the top-matching files with the first heading that contains the hit.
#
# The corpus lives at $NOKIA_SR_CORPUS_DIR (default: <repo>/nokia-docs/MANUAL_MD).
# Output is meant to be consumed by an LLM, not by humans, so it stays terse.
#
# Usage:
#   find-topic.sh <keyword> [keyword ...] [-n N] [--md-only] [-h]
#
# Options:
#   -n N        Top N files to return (default: 5)
#   --md-only   Restrict to *.md files (the script already does this by default;
#               flag kept for explicitness)
#   -h, --help  Show this help and exit
#
# Output (per file, top-N):
#   <hit-count>  <relative-path>
#     <line-no>: <nearest-preceding-# heading>
#     <line-no>: <match-line>     # one example per file

set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# Default corpus lives at <repo>/nokia-docs/MANUAL_MD. From scripts/ that's
# ../../../../nokia-docs/MANUAL_MD (4 levels up to nokia-sr-agent/).
CORPUS_DIR="${NOKIA_SR_CORPUS_DIR:-$SCRIPT_DIR/../../../../nokia-docs/MANUAL_MD}"
TOP_N=5
KEYWORDS=()

usage() {
  cat << 'EOF'
Usage: find-topic.sh <keyword> [keyword ...] [-n N] [--md-only] [-h]

Grep the Nokia SR manual corpus (default: <repo>/nokia-docs/MANUAL_MD) and
return the top-N files by hit count, each with the nearest preceding markdown
heading.

Output is line-oriented and meant to be piped into further analysis or read by
a model. Set NOKIA_SR_CORPUS_DIR to override the corpus path.

Example:
  find-topic.sh "BGP neighbor" -n 3
  NOKIA_SR_CORPUS_DIR=/path/to/MANUAL_MD find-topic.sh "EVPN"
EOF
}

while (( $# )); do
  case "$1" in
    -n) [[ -n ${2:-} ]] || { echo "error: -n requires a number" >&2; exit 2; }; TOP_N=$2; shift 2 ;;
    --md-only) shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "error: unknown flag $1 (use -h for help)" >&2; exit 2 ;;
    *)  KEYWORDS+=("$1"); shift ;;
  esac
done

[[ ${#KEYWORDS[@]} -gt 0 ]] || { usage >&2; exit 2; }
# Normalize the path via `cd` (bash's `[[ -d ]]` does not resolve `..` segments
# in the path string, so we must cd into it first to get an absolute path).
if CORPUS_DIR=$(cd "$CORPUS_DIR" 2>/dev/null && pwd); then :; else
  echo "error: corpus dir not found: $CORPUS_DIR (set NOKIA_SR_CORPUS_DIR)" >&2
  exit 2
fi
# Build a single alternation pattern. ERE syntax (`|` for OR) — works in
# both grep -E and awk's `$0 ~ p`. Use `|` (not `\|`, which awk treats as
# literal).
PATTERN=$(printf '%s|' "${KEYWORDS[@]}")
PATTERN=${PATTERN%|}

# Find the matching files first (faster than counting in a second pass)
mapfile -t MATCHED < <(grep -rilE "$PATTERN" --include='*.md' "$CORPUS_DIR" 2>/dev/null)
[[ ${#MATCHED[@]} -gt 0 ]] || { echo "no matches for: ${KEYWORDS[*]}" >&2; exit 0; }

# Count hits per file, sort desc, take top N
COUNTED=$(mktemp)
trap 'rm -f "$COUNTED"' EXIT
for f in "${MATCHED[@]}"; do
  rel=${f#"$CORPUS_DIR"/}
  # Use awk for counting: GNU grep -ci has a 9999 cap that triggers on large
  # case-insensitive searches, which would distort the ranking. awk counts
  # case-insensitively via IGNORECASE and is exact.
  hits=$(awk -v IGNORECASE=1 -v p="$PATTERN" '
    {
      n = 0
      s = $0
      # Count non-overlapping matches of p in s by repeatedly replacing.
      while ((idx = match(s, p)) > 0) { n++; s = substr(s, idx + RLENGTH) }
      c += n
    }
    END { print c+0 }
  ' "$f" 2>/dev/null)
  printf '%d\t%s\n' "$hits" "$rel" >> "$COUNTED"
done

# For each top file, find the FIRST matching line and the nearest preceding # heading
sort -t$'\t' -k1,1 -nr "$COUNTED" | head -n "$TOP_N" | while IFS=$'\t' read -r hits rel; do
  full="$CORPUS_DIR/$rel"
  printf '%d hits  %s\n' "$hits" "$rel"
  # First matching line number and content
  first=$(grep -niE "$PATTERN" "$full" 2>/dev/null | head -1)
  if [[ -n $first ]]; then
    lineno=${first%%:*}
    lineno=${lineno# *}
    lineno=$(echo "$first" | cut -d: -f1)
    # Nearest preceding markdown heading: walk back from lineno
    heading=$(awk -v target="$lineno" '
      /^#{1,6} / { last_nr=NR; last_h=$0 }
      NR==target { print last_h; exit }
    ' "$full")
    [[ -n $heading ]] && printf '    %s  (heading: %s)\n' "$(echo "$first" | cut -d: -f1-)" "$heading" \
                       || printf '    %s\n' "$(echo "$first" | cut -d: -f1-)"
  fi
  echo
done
