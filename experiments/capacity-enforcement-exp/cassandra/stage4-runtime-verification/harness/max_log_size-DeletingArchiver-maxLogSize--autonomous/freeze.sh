#!/usr/bin/env bash
# Freeze: sha256 of the amended case file and of its prediction/conclusion tables (B2f-B2g, B3f-B3g) plus the
# B2/B3 amendment blocks. Usage: freeze.sh <case-file> <out-dir>
set -euo pipefail
F=$1; O=$2
{ sed -n '/^\*\*B2f\. /,/^\*\*B2h\. /p' "$F"; sed -n '/^\*\*B2-amendments/,/^### B3\./p' "$F";
  sed -n '/^\*\*B3f\. /,/^\*\*B3h\. /p' "$F"; sed -n '/^\*\*B3-amendments/,/^\*\*B4\. /p' "$F"; } > "$O/freeze-pred.txt"
sha256sum "$F" "$O/freeze-pred.txt" | tee "$O/frozen-sha256.txt"
date -u +%FT%TZ | tee -a "$O/frozen-sha256.txt"
