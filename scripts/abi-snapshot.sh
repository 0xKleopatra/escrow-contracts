#!/usr/bin/env bash
# Generates a snapshot of the contract ABI specification from the built WASM.
# The snapshot is committed to verify that contract interface changes are visible in review.
# Updates are required when function signatures or type definitions change, and may require
# a changelog entry if the changes break backward compatibility.
#
# Usage: ./scripts/abi-snapshot.sh
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/build.sh
WASM="target/wasm32v1-none/release/bounty_escrow.wasm"
OUTPUT="docs/contract-spec.json"

# Generate the contract spec from the WASM and save it
stellar contract spec "$WASM" > "$OUTPUT"
echo "Generated contract spec snapshot at $OUTPUT"
