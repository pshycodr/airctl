#!/usr/bin/env bash
set -euo pipefail

if [ ! -f "pyproject.toml" ]; then
  echo "Error: Run this script from the repository root."
  exit 1
fi

FEDORA_VER="${FEDORA_VER:-44}"
OUT_DIR="${OUT_DIR:-out/rpm}"
VERSION="${VERSION:-$(python3 -c 'import sys; sys.path.insert(0, "."); from airctl.config.constants import __version__; print(__version__)')}"
mkdir -p "$OUT_DIR"

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

git archive --format=tar.gz --prefix="airctl-${VERSION}/" HEAD > "$WORK_DIR/airctl-${VERSION}.tar.gz"
cp packaging/rpm/airctl.spec "$WORK_DIR/airctl.spec"

docker run --rm \
  -v "$WORK_DIR:/src" \
  -v "$(cd "$OUT_DIR" && pwd):/out" \
  "fedora:${FEDORA_VER}" \
  bash -euo pipefail -c '
    dnf install -y --setopt=install_weak_deps=False \
      rpm-build rpmdevtools rpmlint dnf-plugins-core \
      pyproject-rpm-macros python3-devel python3-pip python3-setuptools \
      desktop-file-utils appstream python3-dbus-next python3-gobject \
      python3-rich python3-speedtest-cli gtk4 gobject-introspection xorg-x11-server-Xvfb

    rpmdev-setuptree
    cp /src/airctl-*.tar.gz ~/rpmbuild/SOURCES/
    cp /src/airctl.spec ~/rpmbuild/SPECS/

    dnf builddep -y ~/rpmbuild/SPECS/airctl.spec
    rpmbuild -ba ~/rpmbuild/SPECS/airctl.spec

    echo "=== BUILT RPMS ==="
    ls -lh ~/rpmbuild/RPMS/noarch/ ~/rpmbuild/SRPMS/
    rpm -qp --requires ~/rpmbuild/RPMS/noarch/airctl-*.noarch.rpm
    echo "=== RPMLINT ==="
    rpmlint ~/rpmbuild/SPECS/airctl.spec ~/rpmbuild/SRPMS/*.src.rpm ~/rpmbuild/RPMS/noarch/*.noarch.rpm || true

    cp ~/rpmbuild/RPMS/noarch/airctl-*.noarch.rpm /out/
  '
