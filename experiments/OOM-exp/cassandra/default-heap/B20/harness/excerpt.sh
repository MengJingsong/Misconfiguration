#!/usr/bin/env bash
# A11 B20: small text excerpts of one run for the repository (full logs stay on the node).
#   excerpt.sh <run label> <out dir>
set -uo pipefail
RD=/mydata/jingsong-oom/a11-B20/runs/$1; O=$2; mkdir -p "$O"
for f in result.txt run.meta yaml.diff vmflags.txt cmdline.txt verdict.json summary.txt gcwin.txt classhisto-last.txt \
         hprofhist.txt hprofstacks.txt stdout-oom.txt jvmpy-proc-pre.json listing-pre.txt trigger.out baseline.txt \
         heap-post.txt heap-at-cap.txt useful.txt cstats-pre.txt run.log; do
  [ -f "$RD/$f" ] && cp "$RD/$f" "$O/"
done
[ -f "$RD/histo-pre.txt" ] && head -30 "$RD/histo-pre.txt" > "$O/histo-pre-top30.txt"
cat "$RD"/logs/gc.log* 2>/dev/null | grep -E 'Pause (Full|Young|Remark|Cleanup)' | grep -E 'M->' | tail -80 > "$O/gc-tail.txt"
cat "$RD"/logs/gc.log* 2>/dev/null | grep -cE 'Pause Full' > "$O/gc-fullcount.txt"
awk 'NR % 10 == 1' "$RD/heap.csv" 2>/dev/null > "$O/heap-every20s.csv"
grep -E 'Secondary index build' "$RD/cstats.log" 2>/dev/null | awk 'NR % 6 == 1' | tail -60 > "$O/cstats-indexbuild.txt"
grep -h -E 'ERROR|OutOfMemory|Submitting index build|Index build of|Calculated page size' "$RD"/logs/system.log "$RD"/logs/debug.log 2>/dev/null | cut -c1-600 | head -60 > "$O/log-lines.txt"
python3 - "$RD/logs/classhisto.log" > "$O/classhisto-index.txt" 2>/dev/null <<'EOF'
import re, sys
for l in open(sys.argv[1], errors='replace'):
    if re.search(r'Class Histogram \((before|after) full gc\)\s*$', l) or re.search(r'GC\(\d+\) Total ', l) or re.search(r'GC\(\d+\)\s+1:\s', l):
        print(l.rstrip())
EOF
du -sh "$O" | cut -f1
