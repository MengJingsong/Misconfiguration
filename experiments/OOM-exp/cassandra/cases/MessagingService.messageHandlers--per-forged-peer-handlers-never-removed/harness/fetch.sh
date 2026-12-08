#!/usr/bin/env bash
# U20: copy small excerpts of finished runs from pc89 into the case folder's logs/<run>/ (each file < 1 MB). usage: fetch.sh <run-id>...
D=$(cd "$(dirname "$0")/.." && pwd)
for r in "$@"; do
  mkdir -p $D/logs/$r
  ssh pc89 "cd /mydata/s4/u20/runs/$r && python3 -I ../../harness/summarize.py . > summary.txt 2>&1; for f in summary.txt result.txt driver.txt resolved.txt vm-flags.txt jmx-pre.txt jmx-post.txt conn-pre.txt conn-post.txt histo-end.txt heapinfo-end.txt r0-steps.txt r0-s3-bean.txt r0-heapinfo-0.txt r0-heapinfo-3.txt gc-tail.txt gc-fullcount.txt gcshare.txt oome-thread.txt hprofscan.txt post.txt stdout-oom.txt system-counts.txt system-excerpt.txt dns-run.txt ipt-pre.txt ipt-post.txt sysctl-pre.txt sysctl-post.txt sentinel.log tdump-1-eventloop.txt tdump-2-eventloop.txt threadcpu.csv sampler.csv jmx-poll.csv; do [ -f \$f ] && [ \$(stat -c %s \$f) -lt 1000000 ] && echo \$f; done | tar cf - -T - ; true" | tar xf - -C $D/logs/$r
  ssh pc89 "cd /mydata/s4/u20/runs/$r && for f in flood.log flood-1.log flood-2.log flood-3.log flood-4.log; do [ -f \$f ] && { grep -E '^(START|WSTOP|FINAL)' \$f; tail -16 \$f | grep ^PROG; } > /tmp/u20-\$f.x && echo; done; true" >/dev/null
  ssh pc89 "cd /mydata/s4/u20/runs/$r && for f in flood*.log; do [ -f \$f ] && { grep -E '^(START|WSTOP|FINAL)' \$f; tail -16 \$f | grep ^PROG; }; done" > $D/logs/$r/flood-excerpt.txt 2>/dev/null
  ssh pc89 "cd /mydata/s4/u20/runs/$r && for f in r0-histo-*.txt; do [ -f \$f ] && { echo \"== \$f\"; head -43 \$f; tail -1 \$f; }; done" > $D/logs/$r/r0-histo-top40.txt 2>/dev/null
  [ -s $D/logs/$r/r0-histo-top40.txt ] || rm -f $D/logs/$r/r0-histo-top40.txt
  du -sh $D/logs/$r
done
