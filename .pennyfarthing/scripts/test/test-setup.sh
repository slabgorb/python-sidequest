#!/usr/bin/env bash
# test-setup.sh - Test environment setup
#
# For Python projects: no-op (pytest handles its own setup).
# For Node projects: ensures containers are running if needed.
#
# Called by testing-runner before test execution.

set -euo pipefail

generate_run_id() {
    echo "run-$(date +%s)-$$"
}

ensure_test_containers() {
    # Python/pytest projects don't need containers.
    # Override in project-specific scripts if needed.
    :
}
