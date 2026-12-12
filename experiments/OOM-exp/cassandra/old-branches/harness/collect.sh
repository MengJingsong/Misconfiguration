#!/usr/bin/env bash
# Copies the small evidence of each run (no big logs) from pc34 into the repo's run/ folder. Added after the freeze;
# changes no reading.   collect.sh <repo-run-dir>
set -euo pipefail
DST=$1; SRC=/mydata/jingsong-oom/old-branches/runs
for v in 4.0.21 4.1.12; do
  for r in $(ssh pc34 "ls $SRC/$v 2>/dev/null"); do
    d=$DST/$r-$v; mkdir -p "$d"
    for f in readings.json outcome.txt events.txt args.txt V-flags.txt V-cmdline-oom.txt V-config.txt V-yaml.diff V-env.diff \
             V-checks.txt V-jvm-version.txt V-listening.txt V-launch-env.txt launch-oom-lines.txt probe.txt hprof.txt; do
      scp -q "pc34:$SRC/$v/$r/$f" "$d/" 2>/dev/null || true
    done
    ssh pc34 "head -c 6000 $SRC/$v/$r/first-oom.txt 2>/dev/null" > "$d/first-oom-head.txt" || true
    ssh pc34 "grep -vE '^conn [0-9]+ [0-9]+ ok$|sending|open [0-9]+ closed' $SRC/$v/$r/client.out | head -60" > "$d/client-summary.txt" || true
    [ -s "$d/first-oom-head.txt" ] || rm -f "$d/first-oom-head.txt"
  done
done
scp -q pc34:$SRC/summary.txt pc34:$SRC/queue.log "$DST/"
