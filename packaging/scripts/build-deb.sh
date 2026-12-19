#!/usr/bin/env bash
set -euo pipefail

if [ ! -f "pyproject.toml" ]; then
  echo "Error: Run this script from the repository root."
  exit 1
fi

DISTRO="${DISTRO:-ubuntu:24.04}"
OUT_DIR="${OUT_DIR:-out/deb}"
SAFE_TAG="${DISTRO//[:\/]/-}"
mkdir -p "$OUT_DIR"

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

git archive --format=tar HEAD | tar -x -C "$WORK_DIR"
cp -a packaging/debian "$WORK_DIR/debian"
chmod 755 "$WORK_DIR/debian/rules"

docker run --rm \
  -v "$WORK_DIR:/src" \
  -v "$(cd "$OUT_DIR" && pwd):/out" \
  "$DISTRO" \
  bash -euo pipefail -c '
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get install -y --no-install-recommends \
      build-essential dpkg-dev devscripts lintian debhelper dh-sequence-python3 \
      pybuild-plugin-pyproject python3-all python3-setuptools \
      desktop-file-utils appstream \
      python3-dbus-next python3-gi gir1.2-gtk-4.0

    cp -a /src /build
    cd /build
    dpkg-buildpackage -us -uc -b

    DEB_FILE=$(ls -1 /airctl_*.deb | head -n 1)
    echo "=== BUILT: $DEB_FILE ==="
    dpkg-deb -I "$DEB_FILE"
    dpkg-deb -c "$DEB_FILE"
    echo "=== LINTIAN ==="
    lintian --display-info --pedantic "$DEB_FILE" || true

    cp "$DEB_FILE" "/out/$(basename "$DEB_FILE" .deb)-'"$SAFE_TAG"'.deb"
  '
