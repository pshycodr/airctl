#!/usr/bin/env bash
set -euo pipefail

if [ ! -f "pyproject.toml" ]; then
  echo "Error: Run this script from the repository root."
  exit 1
fi

ARCH="${ARCH:-$(uname -m)}"
VERSION="${VERSION:-$(python3 -c 'import sys; sys.path.insert(0, "."); from airctl.config.constants import __version__; print(__version__)')}"
SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct)}"
BINARY_PATH="${BINARY_PATH:-out/airctl.bin}"
OUT_DIR="${OUT_DIR:-out}"
STAGE_DIR="$(mktemp -d)"
trap 'rm -rf "$STAGE_DIR"' EXIT

if [ ! -s "$BINARY_PATH" ]; then
  echo "Binary not found at $BINARY_PATH. Running scripts/build.sh..."
  if [ -z "${VIRTUAL_ENV:-}" ] && [ -d ".venv" ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
  fi
  ./scripts/build.sh
fi

PKG_NAME="airctl-${VERSION}-linux-${ARCH}"
ROOT="${STAGE_DIR}/${PKG_NAME}"

mkdir -p \
  "${ROOT}/bin" \
  "${ROOT}/share/applications" \
  "${ROOT}/share/icons/hicolor/256x256/apps" \
  "$OUT_DIR"

install -m755 "$BINARY_PATH" "${ROOT}/bin/airctl"
install -m644 assets/airctl.desktop "${ROOT}/share/applications/airctl.desktop"
install -m644 assets/airctl.png "${ROOT}/share/icons/hicolor/256x256/apps/airctl.png"
install -m644 LICENSE "${ROOT}/LICENSE"
install -m644 README.md "${ROOT}/README.md"
install -m644 packaging/docs/TARBALL_PORTABILITY.md "${ROOT}/PORTABILITY.md"

TARBALL="${OUT_DIR}/${PKG_NAME}.tar.gz"

tar \
  --sort=name \
  --mtime="@${SOURCE_DATE_EPOCH}" \
  --owner=0 \
  --group=0 \
  --numeric-owner \
  --pax-option=exthdr.name=%d/PaxHeaders/%f,delete=atime,delete=ctime \
  -C "$STAGE_DIR" \
  -cf - "$PKG_NAME" \
  | gzip -n > "$TARBALL"

(
  cd "$OUT_DIR"
  sha256sum "${PKG_NAME}.tar.gz" > SHA256SUMS
)

echo "Created ${TARBALL}"
echo "Checksums written to ${OUT_DIR}/SHA256SUMS"
cat "${OUT_DIR}/SHA256SUMS"
