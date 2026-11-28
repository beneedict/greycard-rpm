#!/bin/bash
# COPR-Quellmethode "Custom" fuer greycard. COPR fuehrt das Skript mit
# Netzwerk aus. Es holt die Spec aus https://github.com/beneedict/greycard-rpm
# und das Tag-Archiv, das die Spec nennt.
set -euo pipefail

git clone --quiet --depth 1 https://github.com/beneedict/greycard-rpm.git pkg
cp pkg/greycard.spec .
rm -rf pkg

spectool -g greycard.spec
ls -la
