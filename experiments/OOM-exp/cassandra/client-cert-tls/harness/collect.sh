#!/usr/bin/env bash
# Copy the small evidence of each run from pc26 into the repo folder run/<RUN>/ (no heap dumps, no PKI, no full logs).
#   collect.sh <run> [<run> ...]      (run on pc26; the repo is on NFS)
set -uo pipefail
SRC=/mydata/jingsong-oom/client-cert-tls/runs
DST=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/cassandra/client-cert-tls/run
PW=$(cat /mydata/jingsong-oom/client-cert-tls/pki/probe-password)
for r in "$@"; do
  s=$SRC/$r; d=$DST/$r; mkdir -p "$d"
  for f in args.txt events.txt outcome.txt readings.json first-oom.txt hprof.txt ss-at-oom.txt tls-log-lines-count.txt \
           V-checks.txt V-env.diff V-flags.txt V-cmdline-oom.txt V-launch-env.txt V-listening.txt V-node.txt \
           V-tcnative-loaded.txt V-yaml.diff probe.csv ss.csv cg.csv samples.csv.gz checks.txt listening.txt \
           probe-smoke.csv tmpl-size.txt; do
    [ -f "$s/$f" ] && cp "$s/$f" "$d/"
  done
  [ -f "$s/hist-at-oom.txt" ] && head -45 "$s/hist-at-oom.txt" > "$d/hist-at-oom-head.txt"
  if [ -f "$s/client.out" ]; then
    if [ "$(wc -l < "$s/client.out")" -gt 2000 ]; then
      { head -20 "$s/client.out"; echo "... ($(wc -l < "$s/client.out") lines; middle cut by collect.sh) ..."; tail -20 "$s/client.out"; } > "$d/client.out"
    else cp "$s/client.out" "$d/"; fi
  fi
  for lg in "$s/V-logs/system.log" "$s/system.log"; do
    [ -f "$lg" ] && grep -E "^(WARN|ERROR)" "$lg" | grep -v "Classpath" | head -150 > "$d/system-warn-error-head.txt"
  done
  # the probe password is throwaway, but keep it out of the repo
  grep -rl -- "$PW" "$d" 2>/dev/null | while read -r f; do sed -i "s/$PW/<redacted>/g" "$f"; done
done
du -sh "$DST"
