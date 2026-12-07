#!/usr/bin/env bash
# Frozen hashes of the amended case file and of its prediction/conclusion sections (run before any reading).
F=${1:-case-amended.md}
sha256sum "$F"
for s in "B2f:B2g" "B2g:B2h" "B3f:B3g" "B3g:B3h"; do a=${s%:*}; b=${s#*:}
  echo "$a $(sed -n "/^\*\*$a\./,/^\*\*$b\./p" "$F" | sed '$d' | sha256sum | cut -c1-64) lines=$(sed -n "/^\*\*$a\./,/^\*\*$b\./p" "$F" | sed '$d' | wc -l)"; done
date
TZ=America/Denver date
