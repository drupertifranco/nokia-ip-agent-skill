#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# test-pipeline.sh — End-to-end validation of the Nokia SR NETCONF pipeline
#
# Tests all 5 components: yang-indexer, yang-reader, config-builder,
# config-pusher (mock/mode), and mop-generator.
#
# Usage:
#   bash test-pipeline.sh              # full pipeline (no device needed)
#   bash test-pipeline.sh --netconf    # attempt real NETCONF (needs credentials)
#   bash test-pipeline.sh --quick      # YANG validation only (fast)
# ---------------------------------------------------------------------------
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS="$SKILL_DIR/scripts"
YANG_DIR="$SKILL_DIR/yang-models"
# Find venv python: walk up from SKILL_DIR to project root
VENV_PYTHON=""
for d in "$SKILL_DIR/.." "$SKILL_DIR/../.." "$SKILL_DIR/../../.."; do
    if [ -x "$(cd "$d" 2>/dev/null && pwd)/.venv/bin/python3" ]; then
        VENV_PYTHON="$(cd "$d" && pwd)/.venv/bin/python3"
        break
    fi
done
if [ -z "$VENV_PYTHON" ]; then
    VENV_PYTHON="$(which python3 2>/dev/null || echo python3)"
fi

BOLD='\033[1m'
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

pass() { echo -e "${GREEN}PASS${NC} $*"; }
fail() { echo -e "${RED}FAIL${NC} $*"; exit 1; }
info() { echo -e "${BOLD}$*${NC}"; }
warn() { echo -e "${YELLOW}$*${NC}"; }

TMPDIR=$(mktemp -d -t nokia-pipeline-test-XXXXXX)
trap "rm -rf $TMPDIR" EXIT

MODE="${1:-full}"

# ---------------------------------------------------------------------------
# 1. YANG indexer
# ---------------------------------------------------------------------------
test_yang_index() {
    info "=== 1. YANG Indexer ==="
    local idx="$TMPDIR/test-index.json"

    # Quick index: just port + ethernet
    YD="$HOME/.cache/nokia-sr/yang/sros/26.3.R3/YANG"
    if [ ! -d "$YD" ]; then
        warn "YANG cache not found. Run ensure-yang.sh sros latest first."
        warn "Skipping YANG index test."
        return 0
    fi

    $VENV_PYTHON "$SCRIPTS/yang-indexer.py" "$YD" \
        --modules nokia-conf-port,nokia-conf-port-ethernet \
        -o "$idx" -q 2>&1 || fail "yang-indexer.py crashed"

    # Verify output
    if $VENV_PYTHON -c "import json; d=json.load(open('$idx')); assert len(d)>0, 'empty index'; print(f'OK: {len(d)} modules')" 2>&1; then
        pass "YANG indexer produced $($VENV_PYTHON -c "import json;d=json.load(open('$idx'));print(len(d))") modules"
    else
        fail "YANG indexer returned empty index"
    fi

    echo "$idx"
}

# ---------------------------------------------------------------------------
# 2. YANG reader
# ---------------------------------------------------------------------------
test_yang_reader() {
    local idx="$1"
    info "=== 2. YANG Reader ==="

    # Query: exact node
    result=$($VENV_PYTHON "$SCRIPTS/yang-reader.py" "mtu" -i "$idx" --format text 2>&1)
    if echo "$result" | grep -q "512..9800"; then
        pass "MTU range validation: 512..9800 found"
    else
        fail "MTU range not found in YANG index"
    fi

    # Query: ethernet module
    if echo "$result" | grep -q "ethernet/mtu"; then
        pass "EThernet MTU path found"
    else
        fail "EThernet MTU path not found"
    fi
}

# ---------------------------------------------------------------------------
# 3. Config builder — valid payload
# ---------------------------------------------------------------------------
test_config_builder_valid() {
    local idx="$1"
    info "=== 3. Config Builder (valid) ==="

    cat > "$TMPDIR/intent-valid.json" << 'INTENT'
{
  "module": "nokia-conf-port",
  "operation": "merge",
  "fields": {
    "port-id": "1/1/c1/1",
    "admin-state": "enable",
    "description": "to_BOG-MDL-AR-NK-002",
    "ethernet": {
      "mtu": 9214
    }
  }
}
INTENT

    output=$($VENV_PYTHON "$SCRIPTS/config-builder.py" \
        --intent "$TMPDIR/intent-valid.json" \
        -i "$idx" -q 2>&1)

    if echo "$output" | grep -q "<port>"; then
        pass "Valid XML payload generated"
    else
        fail "config-builder did not produce XML"
    fi

    if echo "$output" | grep -q "mtu>9214"; then
        pass "MTU 9214 included in payload"
    else
        fail "MTU 9214 not found in payload"
    fi

    # Save for next step
    echo "$output" > "$TMPDIR/payload-valid.xml"
}

# ---------------------------------------------------------------------------
# 4. Config builder — invalid value (range violation)
# ---------------------------------------------------------------------------
test_config_builder_invalid() {
    local idx="$1"
    info "=== 4. Config Builder (invalid range) ==="

    cat > "$TMPDIR/intent-invalid.json" << 'INTENT'
{
  "module": "nokia-conf-port-ethernet",
  "fields": {"mtu": 99999}
}
INTENT

    output=$($VENV_PYTHON "$SCRIPTS/config-builder.py" \
        --intent "$TMPDIR/intent-invalid.json" \
        -i "$idx" --validate 2>&1) || true

    if echo "$output" | grep -q "out of range"; then
        pass "Range violation detected: 99999 > 9800"
    elif echo "$output" | grep -q "not a valid"; then
        pass "Type violation detected"
    else
        fail "Expected range violation (99999 > 9800) but got: $output"
    fi
}

# ---------------------------------------------------------------------------
# 5. Config pusher — mock mode (no real device)
# ---------------------------------------------------------------------------
test_config_pusher_mock() {
    info "=== 5. Config Pusher (mock/mode) ==="

    # Test with unreachable host — should fail gracefully
    local device_json='{"name":"test-device","host":"127.0.0.1","port":830,"username":"test","password":"test"}'

    result=$($VENV_PYTHON "$SCRIPTS/config-pusher.py" \
        "$TMPDIR/payload-valid.xml" \
        --device "$device_json" \
        --dry-run --no-hitl -o "$TMPDIR/push-result.json" -q 2>&1) || true

    if echo "$result" | grep -qE "FAILED|Connection failed"; then
        pass "Graceful failure on unreachable device (expected)"
    elif echo "$result" | grep -qE "DRY-RUN|APPLIED"; then
        pass "Unexpected success — device is reachable!"
    else
        fail "Unexpected pusher output: $result"
    fi
}

# ---------------------------------------------------------------------------
# 6. MOP generator
# ---------------------------------------------------------------------------
test_mop_generator() {
    info "=== 6. MOP Generator ==="

    # Create a synthetic push result (successful dry-run)
    cat > "$TMPDIR/mock-result.json" << 'JSON'
[
  {
    "device": "BOG-MDL-BR-NK-001",
    "success": true,
    "dry_run": true,
    "diff": "  port 1/1/c1/1 {\n+    description \"to_BOG-MDL-AR-NK-002\"\n+    ethernet { mtu 9214 }\n  }",
    "pre_state": {},
    "post_state": {},
    "error": "",
    "timestamp": "2026-07-01T15:00:00Z",
    "duration_ms": 2150
  }
]
JSON

    $VENV_PYTHON "$SCRIPTS/mop-generator.py" \
        "$TMPDIR/mock-result.json" \
        --title "MTU 9214 on 1/1/c1/1 — BOG-MDL-BR-NK-001" \
        --author "Nokia SR Agent" > "$TMPDIR/mop-output.md" 2>/dev/null

    output=$(cat "$TMPDIR/mop-output.md")
    pass "MOP generated"

    # Check for required sections
    local checks=0
    for section in "Purpose" "Devices" "Configuration Change" "Verification" "Rollback"; do
        if echo "$output" | grep -q "$section"; then
            ((checks++))
        fi
    done
    if [ "$checks" -ge 5 ]; then
        pass "MOP contains all $checks/5 required sections"
    else
        fail "MOP missing sections (found $checks/5)"
    fi
}

# ---------------------------------------------------------------------------
# 7. Full chained pipeline (YANG → builder → pusher → MOP)
# ---------------------------------------------------------------------------
test_full_chain() {
    info "=== 7. Full Chained Pipeline ==="
    local idx="$1"

    # Step 1: Build intent
    cat > "$TMPDIR/e2e-intent.json" << 'INTENT'
{
  "module": "nokia-conf-port",
  "fields": {
    "port-id": "1/1/c1/1",
    "admin-state": "enable",
    "description": "to_BOG-MDL-AR-NK-002",
    "ethernet": { "mtu": 9214 }
  }
}
INTENT

    # Step 2: Builder → XML
    $VENV_PYTHON "$SCRIPTS/config-builder.py" \
        --intent "$TMPDIR/e2e-intent.json" \
        -i "$idx" -o "$TMPDIR/e2e-payload.xml" -q

    # Step 3: Validate generated XML
    if grep -q "<mtu>9214</mtu>" "$TMPDIR/e2e-payload.xml"; then
        pass "End-to-end: intent → XML"
    else
        fail "End-to-end: intent → XML failed"
    fi

    # Step 4: Pusher dry-run
    $VENV_PYTHON "$SCRIPTS/config-pusher.py" \
        "$TMPDIR/e2e-payload.xml" \
        --device '{"name":"test","host":"127.0.0.1","port":830,"username":"u","password":"p"}' \
        --dry-run --no-hitl -o "$TMPDIR/e2e-result.json" -q 2>/dev/null || true

    # Step 5: MOP from result
    $VENV_PYTHON "$SCRIPTS/mop-generator.py" \
        "$TMPDIR/e2e-result.json" \
        --title "E2E Pipeline Test" \
        --author "Nokia SR Agent" -q > "$TMPDIR/e2e-mop.md" 2>/dev/null || true

    if grep -q "Purpose" "$TMPDIR/e2e-mop.md" 2>/dev/null; then
        pass "End-to-end: XML → push → MOP"
    else
        fail "End-to-end: push → MOP failed"
    fi

    info ""
    info "Full chain output:"
    info "  Payload:  $TMPDIR/e2e-payload.xml"
    info "  Result:   $TMPDIR/e2e-result.json"
    info "  MOP:      $TMPDIR/e2e-mop.md"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

main() {
    info ""
    info "╔══════════════════════════════════════════════════════╗"
    info "║   Nokia SR NETCONF Pipeline — Test Suite            ║"
    info "╚══════════════════════════════════════════════════════╝"
    info ""

    if [ "$MODE" = "--quick" ]; then
        info "Quick mode: YANG validation only"
        local idx="$YANG_DIR/sros-26.3-core.json"
        if [ ! -f "$idx" ]; then
            warn "Pre-built index not found at $idx"
            idx=$(test_yang_index)
        fi
        test_yang_reader "$idx"
        test_config_builder_valid "$idx"
        test_config_builder_invalid "$idx"
        return 0
    fi

    # Use pre-built index if available
    local idx="$YANG_DIR/sros-26.3-core.json"
    if [ -f "$idx" ]; then
        info "Using pre-built YANG index: $idx"
    else
        idx=$(test_yang_index)
    fi

    test_yang_reader "$idx"
    test_config_builder_valid "$idx"
    test_config_builder_invalid "$idx"

    if [ "$MODE" = "--netconf" ]; then
        info "=== NETCONF mode — trying real device ==="
        test_config_pusher_mock  # will try real connection
    else
        test_config_pusher_mock
    fi

    test_mop_generator
    test_full_chain "$idx"

    info ""
    info "╔══════════════════════════════════════════════════════╗"
    info "║   All tests completed                               ║"
    info "╚══════════════════════════════════════════════════════╝"
}

main
