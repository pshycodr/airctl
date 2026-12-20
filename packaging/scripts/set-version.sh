#!/usr/bin/env bash
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "Usage: $0 <X.Y.Z>" >&2
  exit 1
fi

VERSION="${1#v}"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Invalid version format: $VERSION (expected X.Y.Z)" >&2
  exit 1
fi

if [ ! -f "pyproject.toml" ]; then
  echo "Error: Run this script from the repository root." >&2
  exit 1
fi

TODAY_ISO="$(date -u +%Y-%m-%d)"
TODAY_RFC="$(LC_ALL=C date -u '+%a, %d %b %Y %H:%M:%S +0000')"
TODAY_RPM="$(LC_ALL=C date -u '+%a %b %d %Y')"

sed -i "s/^__version__ = \".*\"/__version__ = \"${VERSION}\"/" airctl/config/constants.py

sed -i "s/^Version:.*/Version:        ${VERSION}/" packaging/rpm/airctl.spec
if ! grep -q -- "- ${VERSION}-1$" packaging/rpm/airctl.spec; then
  sed -i "/^%changelog$/a\\
* ${TODAY_RPM} pshycodr <https://github.com/pshycodr/airctl> - ${VERSION}-1\\
- Release v${VERSION}.\\
" packaging/rpm/airctl.spec
fi

if ! head -n 1 packaging/debian/changelog | grep -q "^airctl (${VERSION}-1) "; then
  TMP_CL="$(mktemp)"
  {
    echo "airctl (${VERSION}-1) unstable; urgency=medium"
    echo ""
    echo "  * Release v${VERSION}."
    echo ""
    echo " -- pshycodr <https://github.com/pshycodr/airctl>  ${TODAY_RFC}"
    echo ""
    cat packaging/debian/changelog
  } > "$TMP_CL"
  mv "$TMP_CL" packaging/debian/changelog
fi

python3 - "$VERSION" "$TODAY_ISO" <<'PY'
import re
import sys
from pathlib import Path

version, today = sys.argv[1], sys.argv[2]
path = Path("packaging/metainfo/io.github.pshycodr.airctl.metainfo.xml")
text = path.read_text(encoding="utf-8")
if f'version="{version}"' not in text:
    entry = (
        f'    <release version="{version}" date="{today}">\n'
        f"      <description>\n"
        f"        <p>Release v{version}.</p>\n"
        f"      </description>\n"
        f"    </release>\n"
    )
    text = re.sub(r"(<releases>\n)", r"\1" + entry, text, count=1)
    path.write_text(text, encoding="utf-8")
PY

for pkg in airctl airctl-bin; do
  sed -i "s/^pkgver=.*/pkgver=${VERSION}/" "packaging/aur/${pkg}/PKGBUILD"
  sed -i "s/^pkgrel=.*/pkgrel=1/" "packaging/aur/${pkg}/PKGBUILD"
  if command -v makepkg >/dev/null 2>&1; then
    (cd "packaging/aur/${pkg}" && makepkg --printsrcinfo > .SRCINFO)
  fi
done

echo "Updated version to ${VERSION} across constants, debian, rpm, metainfo, and AUR PKGBUILDs."
