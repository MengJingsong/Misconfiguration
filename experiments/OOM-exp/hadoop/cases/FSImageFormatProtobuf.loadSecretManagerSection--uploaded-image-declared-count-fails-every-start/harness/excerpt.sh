#!/bin/bash
# U34: copy small per-run records from pc85's run dirs into <out>/<run>/ (no data, no dumps). Usage: excerpt.sh <runs dir> <out>
D=$1; O=$2
for R in $D/*/; do r=$(basename $R); [ $r = golden-check ] && continue; mkdir -p $O/$r
  cp $R/run.log $R/probe.log $R/getconf.txt $R/conf-diff.txt $R/jars.sha $R/L1.txt $R/L2.txt $R/s0-upload-lines.txt $R/dn-limits.txt $O/$r/ 2>/dev/null
  [ -d $R/atk ] && { mkdir -p $O/$r/atk; cp $R/atk/attack.log $R/atk/*.hdr $R/atk/imgcheck-*.txt $O/$r/atk/ 2>/dev/null; for b in $R/atk/p*.body; do [ -e $b ] && head -c 2000 $b > $O/$r/atk/$(basename $b); done; }
  for S in $R/s*/; do s=$(basename $S); mkdir -p $O/$r/$s
    cp $S/exit $S/start $S/ready $S/stop $S/limits.txt $S/listing-after.txt $S/hprof-oome.txt $S/hprof-arrays.txt $S/dump-deleted.txt $S/gc.log $S/ls-root.txt $S/fsck.txt $O/$r/$s/ 2>/dev/null
    { grep -m1 -E '^-XX:' $S/nn.out; grep -E 'Planning to load image|Loaded image for txid|Failed to load image|Failed to load FSImage|Exiting with status|Dumping heap|Heap dump file|Loaded FSImage|Recovering unfinalized|SHUTDOWN_MSG' $S/nn.out;
      echo '--- first exception with 22 lines below'; grep -m1 -A22 -E '^(java|org)\.[A-Za-z0-9.$]*(Error|Exception)' $S/nn.out; } > $O/$r/$s/nn-excerpt.txt
    [ $s = s0 ] && grep -E 'ImageServlet|TransferFsImage|NNStorageRetentionManager|Downloaded file|Purging|retain' $S/nn.out | cut -c1-400 > $O/$r/$s/nn-servlet-lines.txt
  done
done
