#!/bin/bash
# U6 small per-run excerpts for the case folder's logs/ (added by the resumed stage-2 session, 2026-12-06).
# Usage: excerpt.sh <run>... ; writes /mydata/jingsong-oom/U6/excerpts/<run>/ (no dumps, no full GC/NN logs).
BASE=/mydata/jingsong-oom/U6
for RUN in "$@"; do
  R=$BASE/runs/$RUN; X=$BASE/excerpts/$RUN; mkdir -p $X
  for f in run.log endpoint.txt gcstw.txt getconf.txt env.txt vmflags.txt cmdline.txt conf-diff.txt common-jar.sha mktree.txt newconn.txt; do
    [ -e $R/$f ] && head -c 20000 $R/$f > $X/$f; done
  [ -e $R/dump-analysis.txt ] && grep -v -E '^\s*$|Object Query Language|All Classes|OQL Help' $R/dump-analysis.txt | head -c 12000 > $X/dump-analysis.txt
  for h in $R/histo-*.txt; do [ -e $h ] && head -32 $h > $X/$(basename $h); done
  for a in $R/attack-*.jsonl; do [ -e $a ] && grep -v '"ev":"sent"' $a | head -60 > $X/$(basename $a); done
  awk 'NR%10==1' $R/sampler.log > $X/sampler-every10s.txt
  awk '$3!="OK" || NR%10==1' $R/probe.log | head -400 > $X/probe-every10th-and-failures.txt
  [ -e $R/jstat.log ] && awk 'NR==1 || NR%10==2' $R/jstat.log | head -300 > $X/jstat-every10s.txt
  grep -E 'Full GC' $R/gc.log | tail -5 | cut -c1-400 > $X/gc-fullgc-tail.txt
  NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null); NNOUT=${NNLOG%.log}.out
  [ -n "$NNLOG" ] && grep -n -E 'OutOfMemoryError|Bug in read selector|Exiting with status|Out of Memory in server select|DIAG-I1|output error|Connection reset|Checking for old call|received Runtime exception|[Pp]urg(e|ing) ' $NNLOG | cut -c1-260 | head -150 > $X/namenode-markers.txt
  [ -e "$NNOUT" ] && grep -E 'Exception in thread|OutOfMemoryError|Dumping heap|Heap dump file' $NNOUT | cut -c1-260 | head -60 > $X/namenode-out-errors.txt
  for s in ss-holdend.txt ss-b1.txt ss-pause.txt; do [ -e $R/$s ] && cut -c1-200 $R/$s | head -30 > $X/$s; done
  [ -e $R/threads-end.txt ] && grep -E '^"(IPC Server|Socket Reader)' $R/threads-end.txt | cut -c1-120 > $X/ipc-threads-end.txt
done
