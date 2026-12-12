#!/bin/bash
# U12 RPC-TLS (added after the freeze; changes no reading): copy the small per-run evidence from pc75 into ../run/<RUN>/.
# Usage (coordinator): collect.sh RUN...   The store password never appears in these files (run_tls.sh redacts the
# conf diff and /conf); the script refuses to copy a file that contains it.
set -euo pipefail
B=/mydata/jingsong-oom/hbase-u12-tls
HERE=$(cd "$(dirname "$0")/.." && pwd)
PW=$(ssh pc75 "cat $B/pki/pw")
for RUN in "$@"; do
  D=$HERE/run/$RUN; mkdir -p "$D"
  ssh pc75 "cd $B/runs/$RUN && tar cf - run.log out/times.txt out/readings.json out/analysis.json out/V-checks.txt out/V-tlsinfo.txt \
    out/resolved-conf.txt out/rs-vm-hits.txt out/rs-log-hits.txt out/rs-warn-error-after-TA-head.txt out/attacker.tsv \
    out/conf-diff.txt out/setup.log out/control.csv out/master-server-end.json out/nmt-diff-stalled.txt 2>/dev/null; true" | tar xf - -C "$D" || true
  mv "$D"/out/* "$D"/ && rmdir "$D/out"
  cut -c1-400 "$D/rs-log-hits.txt" | head -80 > "$D/rs-log-hits-head.txt" && rm "$D/rs-log-hits.txt"
  gzip -9f "$D/control.csv"
  if grep -rlF "$PW" "$D" >/dev/null 2>&1; then echo "password found in $D: removing"; rm -rf "$D"; exit 1; fi
  echo "$RUN: $(du -sh "$D" | cut -f1)"
done
