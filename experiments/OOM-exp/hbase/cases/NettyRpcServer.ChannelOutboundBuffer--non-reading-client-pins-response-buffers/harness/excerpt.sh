#!/usr/bin/env bash
# Copy the small per-run files into $U/excerpts/<run>/ (this folder's logs/<run>/ in the repository). ON the node.
U=/mydata/jingsong-oom-hbase/U5
for R in $U/runs/*/; do n=$(basename $R); E=$U/excerpts/$n; mkdir -p $E
  for f in meta.txt summary.txt endpoint-out.txt endpoint-log.txt master-expired.txt rs-conf-keys.txt vmflags-short.txt env.txt hist-*.txt ss-b0.txt; do
    [ -e "$R/$f" ] && cp "$R/$f" "$E/"; done
  [ -e $R/dump-analysis.txt ] && head -170 $R/dump-analysis.txt > $E/dump-analysis.txt
  for c in $R/client-*.log; do [ -e "$c" ] && { head -12 "$c"; echo ...; tail -8 "$c"; } > $E/$(basename $c); done
  [ -e $R/rs-gc.log ] && tail -40 $R/rs-gc.log > $E/rs-gc-tail.txt
  [ -e $R/rs-out-capture.txt ] && head -20 $R/rs-out-capture.txt > $E/rs-out-capture.txt
  [ -e $R/samples/histo.txt ] && tail -40 $R/samples/histo.txt > $E/histo-last.txt
done
du -sh $U/excerpts
