#!/usr/bin/env bash
# Freeze: sha256 of the amended case file and of its prediction/conclusion tables (B2f-B2g, B3f-B3g, up to B2h/B3h)
# plus every stage-4 amendment block (lines from "> **S4-A" to the next blank line). Usage: freeze.sh <case-file> <out-dir>
set -euo pipefail
F=$1; O=$2
{ sed -n '/^\*\*B2f\. /,/^\*\*B2h\. /p' "$F"; sed -n '/^\*\*B3f\. /,/^\*\*B3h\. /p' "$F";
  awk '/^> \*\*S4-A/{p=1} p&&/^$/{p=0} p' "$F"; } > "$O/freeze-pred.txt"
sha256sum "$F" "$O/freeze-pred.txt" | tee "$O/frozen-sha256.txt"
date -u +%FT%TZ | tee -a "$O/frozen-sha256.txt"
