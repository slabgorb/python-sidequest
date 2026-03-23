#!/usr/bin/env bash
# test-cache.sh - Test result caching based on source file checksums
#
# Avoids redundant full-suite runs when source hasn't changed since last
# verified test pass. Used by testing-runner and reviewer-preflight.
#
# Cache format: .session/.test-cache-{story_id}.json
# {
#   "checksum": "<sha256 of changed files>",
#   "result": "pass|fail",
#   "passed": N,
#   "failed": N,
#   "skipped": N,
#   "duration": "Xs",
#   "timestamp": "ISO8601"
# }

set -euo pipefail

CACHE_DIR=".session"

# Compute checksum of all tracked files that differ from base branch.
# This captures the exact state of code that tests ran against.
_compute_source_checksum() {
    local base_branch="${1:-develop}"
    # Hash the diff content itself — if code hasn't changed, checksum matches
    git diff "${base_branch}...HEAD" -- '*.py' '*.ts' '*.tsx' '*.js' '*.go' 2>/dev/null \
        | shasum -a 256 \
        | cut -d' ' -f1
}

# Get cache file path for a session file
_cache_path() {
    local session_file="$1"
    local story_id
    story_id=$(basename "$session_file" | sed 's/-session\.md$//')
    echo "${CACHE_DIR}/.test-cache-${story_id}.json"
}

# Check if cache is valid (exists and checksum matches current code state)
test_cache_valid() {
    local session_file="$1"
    local cache_file
    cache_file=$(_cache_path "$session_file")

    if [[ ! -f "$cache_file" ]]; then
        return 1
    fi

    local cached_checksum current_checksum
    cached_checksum=$(python3 -c "import json; print(json.load(open('${cache_file}'))['checksum'])" 2>/dev/null || echo "")
    current_checksum=$(_compute_source_checksum)

    if [[ -z "$cached_checksum" || "$cached_checksum" != "$current_checksum" ]]; then
        return 1
    fi

    return 0
}

# Read a field from the cache
test_cache_get() {
    local session_file="$1"
    local field="$2"
    local cache_file
    cache_file=$(_cache_path "$session_file")

    python3 -c "import json; print(json.load(open('${cache_file}'))['${field}'])" 2>/dev/null || echo ""
}

# Write test results to cache
test_cache_write() {
    local session_file="$1"
    local result="$2"
    local passed="${3:-0}"
    local failed="${4:-0}"
    local skipped="${5:-0}"
    local duration="${6:-0s}"
    local cache_file
    cache_file=$(_cache_path "$session_file")

    local checksum
    checksum=$(_compute_source_checksum)
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

    mkdir -p "$(dirname "$cache_file")"

    python3 -c "
import json
data = {
    'checksum': '${checksum}',
    'result': '${result}',
    'passed': ${passed},
    'failed': ${failed},
    'skipped': ${skipped},
    'duration': '${duration}',
    'timestamp': '${timestamp}'
}
with open('${cache_file}', 'w') as f:
    json.dump(data, f, indent=2)
"
}

# Invalidate cache for a session
test_cache_invalidate() {
    local session_file="$1"
    local cache_file
    cache_file=$(_cache_path "$session_file")
    rm -f "$cache_file"
}
