#!/usr/bin/env bash
# Setzt die Version in greycard.spec und legt einen Changelog-Eintrag an.
#     scripts/bump.sh 0.14.0
set -euo pipefail

v=${1:?Aufruf: scripts/bump.sh <version-ohne-v>}
spec="$(cd "$(dirname "$0")/.." && pwd)/greycard.spec"

# RPM erlaubt in Version: nur Ziffern und Punkte. Ein Prerelease wie
# 0.14.0-rc1 wuerde erst beim Bau scheitern; hier abweisen.
if ! [[ "$v" =~ ^[0-9]+(\.[0-9]+)*$ ]]; then
  echo "Ungueltige Version: $v" >&2
  echo "Erlaubt sind nur Ziffern, durch Punkte getrennt, z. B. 0.14.0." >&2
  echo "Prereleases werden nicht paketiert." >&2
  exit 1
fi

# Steht die Version schon drin, ist nichts zu tun. Sonst entstuende bei
# jedem Lauf ein weiterer Changelog-Eintrag.
current="$(sed -n 's/^Version:[[:space:]]*//p' "$spec")"
if [[ "$current" == "$v" ]]; then
  echo "Version $v steht bereits in $spec, nichts zu tun."
  exit 0
fi

sed -i -E "s/^Version:[[:space:]]+.*/Version:        $v/" "$spec"
sed -i -E "s/^Release:[[:space:]]+.*/Release:        1%{?dist}/" "$spec"

entry="* $(LC_ALL=C date -u '+%a %b %d %Y') Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - $v-1
- Update auf greycard $v"

python3 - "$spec" "$entry" <<'PY'
import sys

path, entry = sys.argv[1], sys.argv[2]
text = open(path).read()
marker = "%changelog\n"
i = text.index(marker) + len(marker)
open(path, "w").write(text[:i] + entry + "\n\n" + text[i:])
PY

grep -n -E '^(Version|Release):' "$spec"
