#!/usr/bin/env bash
# Download the pinned Unicode data files used by the detector.
# The version is recorded in data/unicode/VERSION so experiments can cite it.
set -euo pipefail

UNICODE_VERSION="16.0.0"
TARGET_DIR="$(cd "$(dirname "$0")/.." && pwd)/data/unicode"
mkdir -p "$TARGET_DIR"

echo "Downloading Unicode ${UNICODE_VERSION} data files to ${TARGET_DIR}"
curl -fsSL "https://www.unicode.org/Public/security/${UNICODE_VERSION}/confusables.txt" \
    -o "${TARGET_DIR}/confusables.txt"
curl -fsSL "https://www.unicode.org/Public/${UNICODE_VERSION}/ucd/Scripts.txt" \
    -o "${TARGET_DIR}/Scripts.txt"

echo "${UNICODE_VERSION}" > "${TARGET_DIR}/VERSION"
echo "Done. Version pinned: $(cat "${TARGET_DIR}/VERSION")"
