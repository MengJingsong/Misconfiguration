#!/bin/bash
# B9 (from B6's): small per-run excerpts for the repo (logs/<run>/): run.log, endpoint.txt, attacker.log (cut), jmx and gc
# summaries, GC-log tail, rs-vmflags, conf-diff, RS log lines (responseTooLarge / Large batch / OOM / FATAL), rs-vm.log OOM
# lines, jstat around the end, jstack handler-stack sample, dump analysis (DIAG), histograms. Usage: excerpt.sh <out dir> <run>...
B=/mydata/jingsong-oom-hbase/B9; O=$1; shift
for r in "$@"; do
  R=$B/runs/$r; E=$O/$r; mkdir -p $E
  cp $R/run.log $R/endpoint.txt $R/rs-vmflags.txt $R/conf-diff.txt $R/server-jar.sha $R/b9-region-pre.txt $E/ 2>/dev/null
  cut -c1-400 $R/attacker.log | grep -v heartbeat > $E/attacker.log; grep heartbeat $R/attacker.log | tail -3 >> $E/attacker.log
  python3 $B/harness/jmxsum.py $R > $E/jmx-summary.txt 2>&1
  python3 $B/harness/gcsum.py $R > $E/gc-summary.txt 2>&1
  tail -30 $R/logs/gc-rs.log | cut -c1-400 > $E/gc-tail.txt 2>/dev/null
  tail -60 $R/jstat.log > $E/jstat-tail.txt 2>/dev/null
  grep -h -E 'responseTooLarge|Large batch operation|java.lang.OutOfMemoryError|OutOfDirectMemoryError|Run out of memory|FATAL|ABORTING|Unexpected throwable' $R/logs/*regionserver*.log 2>/dev/null | cut -c1-700 | head -40 > $E/rs-log-lines.txt
  grep -h -B2 -A30 -m1 'java.lang.OutOfMemoryError' $R/logs/*regionserver*.log 2>/dev/null | cut -c1-300 > $E/rs-log-first-oom.txt
  grep -v '^ *$' $R/logs/rs-vm.log 2>/dev/null | grep -E -B3 -A6 'OutOfMemoryError|OnOutOfMemoryError|Executing' | head -60 | cut -c1-300 > $E/rs-vm-oom-lines.txt
  grep -h 'Connection from' $R/logs/SecurityAuth.audit 2>/dev/null | grep -E 'mallory|victim' > $E/audit-clients.txt
  awk '/^###/{ts=$2} /Internal|^Total/{print ts, $0}' $R/nmt.log 2>/dev/null | tr -s ' ' > $E/nmt-internal.txt
  # last jstack dump with a handler inside the refusal loop: those handler blocks only
  python3 - $R/jstack.log > $E/jstack-handlers-last.txt <<'PY'
import sys
d = open(sys.argv[1], errors='replace').read().split('### JSTACK ')[1:]
sel = [x for x in d if 'doNonAtomicRegionMutation' in x or 'createHeaderAndMessageBytes' in x]
if sel:
    x = sel[-1]; print('### JSTACK', x.split('\n', 1)[0], '(last dump with a handler in the multi path; %d such dumps of %d)' % (len(sel), len(d)))
    for bl in x.split('\n\n'):
        if 'doNonAtomicRegionMutation' in bl or 'createHeaderAndMessageBytes' in bl: print('\n'.join(bl.split('\n')[:22])); print()
else: print('no dump with a handler in the multi path; dumps:', len(d))
PY
  [ -f $R/dump-analysis.txt ] && { cp $R/dump-analysis.txt $E/dump-analysis.txt; grep -B1 -A24 'OutOfMemoryError.<init>' $R/dump-analysis.txt.stacks > $E/oom-thread-stack.txt; }
  [ -f $R/histo-pre.txt ] && head -25 $R/histo-pre.txt > $E/histo-pre-head.txt && tail -1 $R/histo-pre.txt >> $E/histo-pre-head.txt
  [ -f $R/histo-post.txt ] && head -25 $R/histo-post.txt > $E/histo-post-head.txt && tail -1 $R/histo-post.txt >> $E/histo-post-head.txt
  python3 $B/harness/summarize.py $R >> $O/summary-all.jsonl
done
