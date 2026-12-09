#!/bin/bash
# B6: small per-run excerpts for the repo (logs/<run>/): run.log, endpoint.txt, attacker.log, probe summary, jmx summary,
# gc summary + last 30 GC-log lines, rs-vmflags, conf-diff, responseTooLarge/OOM/ODME lines, dump analysis (DIAG).
# Usage: excerpt.sh <out dir> <run>...
B=/mydata/jingsong-oom-hbase/B6; O=$1; shift
for r in "$@"; do
  R=$B/runs/$r; E=$O/$r; mkdir -p $E
  cp $R/run.log $R/endpoint.txt $R/attacker.log $R/rs-vmflags.txt $R/conf-diff.txt $E/ 2>/dev/null
  cut -c1-300 $R/attacker.log > $E/attacker.log
  python3 $B/harness/jmxsum.py $R > $E/jmx-summary.txt 2>&1
  python3 $B/harness/gcsum.py $R > $E/gc-summary.txt 2>&1
  tail -30 $R/logs/gc-rs.log | cut -c1-400 > $E/gc-tail.txt 2>/dev/null
  grep -h -E 'responseTooLarge|java.lang.OutOfMemoryError|OutOfDirectMemoryError|Run out of memory|max capacity' $R/logs/*regionserver*.log 2>/dev/null | cut -c1-700 | head -20 > $E/rs-log-lines.txt
  grep -h 'Connection from' $R/logs/SecurityAuth.audit 2>/dev/null | grep mallory > $E/audit-attacker.txt
  awk '/^###/{ts=$2} /Internal|^Total/{print ts, $0}' $R/nmt.log 2>/dev/null | tr -s ' ' > $E/nmt-internal.txt
  [ -f $R/dump-analysis.txt ] && { grep -v '^ *$' $R/dump-analysis.txt | grep -v 'Object Query Language\|All Classes\|OQL Help' > $E/dump-analysis.txt; grep -B1 -A16 'OutOfMemoryError.<init>' $R/dump-analysis.txt.stacks > $E/oom-thread-stack.txt; }
  [ -f $R/histo-pre.txt ] && head -15 $R/histo-pre.txt > $E/histo-pre-head.txt && tail -1 $R/histo-pre.txt >> $E/histo-pre-head.txt
  [ -f $R/histo-post.txt ] && head -15 $R/histo-post.txt > $E/histo-post-head.txt && tail -1 $R/histo-post.txt >> $E/histo-post-head.txt
  python3 $B/harness/summarize.py $R >> $O/summary-all.jsonl
done
