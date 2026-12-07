#!/bin/bash
# U4: copy small per-run excerpts to <dest>/<run>/ (run on pc72). Usage: excerpt.sh <dest> <run-dir> ...
DEST=$1; shift
for R in "$@"; do
  r=$(basename $R); o=$DEST/$r; mkdir -p $o
  sort -u $R/run.log | sort -n > $o/run.log
  for f in endpoint.txt conf-diff.txt getconf.txt vmflags.txt env.txt cmdline.txt edits-sizes.txt deleted-dumps.txt savens.txt; do
    [ -e $R/$f ] && cp $R/$f $o/; done
  for f in $R/attack-*.jsonl; do [ -e $f ] && { head -c 400000 $f > $o/$(basename $f); }; done
  for f in $R/dump-*.txt; do [ -e $f ] && cp $f $o/; done
  for f in $R/oev-*.txt; do [ -e $f ] && cp $f $o/; done
  for f in $R/histo-*.txt; do [ -e $f ] && { head -25 $f; grep '^Total' $f; } > $o/$(basename $f); done
  for f in $R/gc*.log; do [ -e $f ] && grep -E 'Full GC|OutOfMemory' $f | cut -c1-330 > $o/$(basename $f .log)-full.txt; done
  [ -e $R/probe.log ] && gzip -c $R/probe.log > $o/probe.log.gz
  [ -e $R/sampler.log ] && gzip -c $R/sampler.log > $o/sampler.log.gz
  L=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null | head -1)
  [ -n "$L" ] && grep -n -E -A30 'OutOfMemoryError' $L | head -200 | cut -c1-400 > $o/nn-oom-excerpt.txt
  [ -n "$L" ] && grep -n -E 'STARTUP_MSG: Starting|Loaded [0-9]+ edits|Edits file|Image file|Loading .* INodes|Leaving safe mode|SHUTDOWN_MSG|Exiting with status|Could not sync|serial number map|Saving image|Start loading edits|replaying edit log' $L | cut -c1-300 | head -80 > $o/nn-markers.txt
  python3 -I $(dirname $0)/summarize.py $R > $o/summary.json
done
