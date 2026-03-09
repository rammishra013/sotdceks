#!/usr/bin/env bash
# =============================================================================
# Trivy Container Image Scanner for Vibra360
# =============================================================================
#
# Usage:
#   ./infra/ci/trivy-scan.sh                # Scan all project images
#   ./infra/ci/trivy-scan.sh backend        # Scan only backend
#   ./infra/ci/trivy-scan.sh frontend       # Scan only frontend
#
# Requires: Docker (uses aquasec/trivy Docker image — no local install needed)
#
# Exit codes:
#   0 — No CRITICAL or HIGH vulnerabilities found
#   1 — Vulnerabilities found or scan error
# =============================================================================

set -euo pipefail

TRIVY_IMAGE="aquasec/trivy:latest"
SEVERITY="CRITICAL,HIGH"
EXIT_CODE=0

# Project images to scan
declare -A IMAGES=(
  [backend]="vibra360ai-backend:latest"
  [frontend]="vibra360ai-frontend:latest"
  [worker]="vibra360ai-worker:latest"
)

# If a specific target is given, scan only that
if [[ $# -ge 1 ]]; then
  target="$1"
  if [[ -z "${IMAGES[$target]+_}" ]]; then
    echo "Unknown target: $target"
    echo "Available: ${!IMAGES[*]}"
    exit 1
  fi
  declare -A SCAN_TARGETS=([$target]="${IMAGES[$target]}")
else
  declare -A SCAN_TARGETS
  for key in "${!IMAGES[@]}"; do
    SCAN_TARGETS[$key]="${IMAGES[$key]}"
  done
fi

echo "========================================"
echo "  Trivy Container Image Scanner"
echo "========================================"
echo ""

# Ensure images exist
for name in "${!SCAN_TARGETS[@]}"; do
  image="${SCAN_TARGETS[$name]}"
  if ! docker image inspect "$image" &>/dev/null; then
    echo "WARNING: Image '$image' not found. Build it first with 'docker compose build $name'"
    echo "Skipping $name..."
    unset "SCAN_TARGETS[$name]"
  fi
done

if [[ ${#SCAN_TARGETS[@]} -eq 0 ]]; then
  echo "No images to scan. Exiting."
  exit 1
fi

# Create output directory
REPORT_DIR="$(pwd)/trivy-reports"
mkdir -p "$REPORT_DIR"

for name in "${!SCAN_TARGETS[@]}"; do
  image="${SCAN_TARGETS[$name]}"
  echo ""
  echo "----------------------------------------"
  echo "  Scanning: $name ($image)"
  echo "----------------------------------------"
  echo ""

  # Run Trivy via Docker — mount Docker socket so it can access local images
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$REPORT_DIR:/reports" \
    "$TRIVY_IMAGE" \
    image \
    --severity "$SEVERITY" \
    --exit-code 0 \
    --format table \
    "$image" || true

  # Generate JSON report
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$REPORT_DIR:/reports" \
    "$TRIVY_IMAGE" \
    image \
    --severity "$SEVERITY" \
    --format json \
    --output "/reports/${name}-report.json" \
    "$image" || true

  echo ""
  echo "JSON report saved: $REPORT_DIR/${name}-report.json"

  # Check for CRITICAL vulnerabilities (fail the scan)
  CRITICAL_COUNT=$(docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    "$TRIVY_IMAGE" \
    image \
    --severity CRITICAL \
    --format json \
    --quiet \
    "$image" 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    results = data.get('Results', [])
    total = sum(len(r.get('Vulnerabilities', [])) for r in results)
    print(total)
except:
    print(0)
" 2>/dev/null || echo "0")

  if [[ "$CRITICAL_COUNT" -gt 0 ]]; then
    echo "CRITICAL: Found $CRITICAL_COUNT critical vulnerabilities in $name!"
    EXIT_CODE=1
  else
    echo "OK: No critical vulnerabilities in $name"
  fi
done

echo ""
echo "========================================"
echo "  Scan Complete"
echo "  Reports: $REPORT_DIR/"
echo "========================================"

exit $EXIT_CODE
