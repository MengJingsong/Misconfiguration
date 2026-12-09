#!/usr/bin/env bash
# Copies small run-1 excerpts from pc91 to ~/writeup-hbase/s4/o61/run1/ (run on pc63).
set -euo pipefail
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
L=~/writeup-hbase/s4/o61/run1
mkdir -p "$L/unit" "$L/cluster"
for t in U-direct U-viaMaster1M U-viaMaster16M U-viaMaster256M; do
  mkdir -p "$L/unit/$t"
  for f in o61-lines.txt surefire-summary.txt test-sha256.txt output-size.txt output-fatal-lines.txt org.apache.hadoop.hbase.monitoring.TestRsFatalsBound.txt; do
    scp -q "pc91:$R/unit/$t/$f" "$L/unit/$t/" 2>/dev/null || true
  done
  ssh pc91 "grep -v '^\[INFO\] Download' $R/unit/$t/unit-run.log | tail -40" > "$L/unit/$t/unit-run-tail.txt"
done
for s in C1M-a C16M-a C256M-a C1M-b C16M-b C256M-b K0; do
  mkdir -p "$L/cluster/$s"
  ssh pc91 "cd $R/cluster/$s && tar cf - cluster-run.log heap-*.json load-*.out vm-flags.txt master-cmdline.txt leftovers-*.txt key0-*.txt master-log-fatal-lines.txt dump-*.size conf/hbase-site.xml 2>/dev/null" | tar xf - -C "$L/cluster/$s" || true
  ssh pc91 "f=\$(ls $R/cluster/$s/logs/hbase-*-master-*.log 2>/dev/null | head -1); [ -n \"\$f\" ] && { head -60 \"\$f\" | cut -c1-300; echo '...'; grep -n -m5 'reported a fatal error' \"\$f\" | cut -c1-300; echo '...'; grep -n 'ERROR\|Exception' \"\$f\" | grep -v 'reported a fatal' | head -40 | cut -c1-300; echo '...'; tail -30 \"\$f\" | cut -c1-300; }" > "$L/cluster/$s/master-log-excerpt.txt" || true
done
ssh pc91 "grep -v '^\[INFO\]' $R/run-chain.out | cut -c1-400" > "$L/run-chain.out.txt"
du -sh "$L"
