#!/bin/bash
# B13: copy small excerpts of finished runs from pc72 into the case folder's logs/<run>/ (run from the session machine).
# Usage: excerpt.sh <run>...
C=$(cd "$(dirname "$0")/.." && pwd); B=/mydata/jingsong-oom/B13/runs
for r in "$@"; do
  mkdir -p $C/logs/$r
  for f in run.log endpoint.txt dump-analysis.txt made.txt files-count.txt getconf.txt env.txt vmflags.txt deleted-dumps.txt conf-diff.txt rm-diag-len.txt; do
    scp -q pc72:$B/$r/$f $C/logs/$r/ 2>/dev/null; done
  ssh -n pc72 "mkdir -p /mydata/jingsong-oom/B13/xtmp; cd $B/$r; for h in histo-*.txt; do [ -e \$h ] && head -14 \$h > /mydata/jingsong-oom/B13/xtmp/b13x-\$h && echo \$h; done; awk 'NR==1 || NR%20==0' jstat.log > /mydata/jingsong-oom/B13/xtmp/b13x-jstat-every5s.txt; grep -E 'jmx|rm ' probe.log | tail -40 > /mydata/jingsong-oom/B13/xtmp/b13x-probe-tail.txt; awk '\$3!=200' probe.log | grep ' nm ' | head -40 > /mydata/jingsong-oom/B13/xtmp/b13x-probe-nm-non200.txt; grep -E 'Full GC' gc-nm.log | tail -30 > /mydata/jingsong-oom/B13/xtmp/b13x-gc-full-tail.txt; grep -E 'Container launch failed|transitioned from RUNNING to|Relaunching Container|OutOfMemoryError|Caught exception|threw an Error|Halting|Error in dispatcher|SHUTDOWN' logs/nm.log | cut -c1-300 > /mydata/jingsong-oom/B13/xtmp/b13x-nm-markers.txt; grep -o -E 'diagnostics=.{0,300}|Error files: .{0,200}' submit.log | tail -3 > /mydata/jingsong-oom/B13/xtmp/b13x-submit-diag.txt 2>/dev/null; true" | while read h; do scp -q pc72:/mydata/jingsong-oom/B13/xtmp/b13x-$h $C/logs/$r/${h%.txt}-top.txt; done
  for x in jstat-every5s probe-tail probe-nm-non200 gc-full-tail nm-markers submit-diag; do scp -q pc72:/mydata/jingsong-oom/B13/xtmp/b13x-$x.txt $C/logs/$r/$x.txt; done
  ssh -n pc72 'rm -f /mydata/jingsong-oom/B13/xtmp/b13x-*'
  [ -s $C/logs/$r/rm-diag-len.txt ] && { head -5 $C/logs/$r/rm-diag-len.txt > $C/logs/$r/rm-diag-len.head; mv $C/logs/$r/rm-diag-len.head $C/logs/$r/rm-diag-len.txt; }
done
