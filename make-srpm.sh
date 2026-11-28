#!/usr/bin/env bash
# Erzeugt das Quellpaket (SRPM) fuer greycard in out/.
# Die Version kommt aus greycard.spec, das Tag-Archiv von GitHub.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$DIR/out"
mkdir -p "$OUT"

cp "$DIR/greycard.spec" "$OUT/"
spectool -g -C "$OUT" "$OUT/greycard.spec"
rpmbuild -bs \
	--define "_sourcedir $OUT" \
	--define "_srcrpmdir $OUT" \
	"$OUT/greycard.spec"

ls -1 "$OUT"/*.src.rpm
