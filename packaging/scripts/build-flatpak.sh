#!/usr/bin/env bash
set -euo pipefail

if [ ! -f "pyproject.toml" ]; then
  echo "Error: Run this script from the repository root."
  exit 1
fi

ARCH="${ARCH:-$(uname -m)}"
OUT_DIR="${OUT_DIR:-out/flatpak}"
APP_ID="io.github.pshycodr.airctl"
MANIFEST="packaging/flatpak/${APP_ID}.yml"
REPO_DIR="${OUT_DIR}/repo"
BUILD_DIR="${OUT_DIR}/build"
BUNDLE="${OUT_DIR}/${APP_ID}-${ARCH}.flatpak"

mkdir -p "$OUT_DIR"

flatpak-builder \
  --repo="$REPO_DIR" \
  --force-clean \
  "$BUILD_DIR" \
  "$MANIFEST"

flatpak build-bundle \
  "$REPO_DIR" \
  "$BUNDLE" \
  "$APP_ID"

echo "Created Flatpak bundle at ${BUNDLE}"
