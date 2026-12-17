#!/bin/bash
# V3 batch driver: one run per line of the spec file (VAR=value ...); sequential; stops on a STOP file.
# After a run that left a heap dump: HprofChain analysis, then the dump is deleted (size and sha256 prefix kept).
SPEC=$1; BASE=/mydata/bl1-verify/V3; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo $$ > /mydata/s4/DRIVER-bl1-V3.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $HN/run.sh >> $BASE/batch.log 2>&1
  RUN=$(echo "$line" | tr ' ' '\n' | grep '^RUN=' | cut -d= -f2)
  for D in $BASE/$RUN/*.hprof; do
    [ -e "$D" ] || continue
    echo "$(date) analysing $D" >> $BASE/batch.log
    echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $BASE/$RUN/dump-id.txt
    nice $J8/bin/java -Xmx24g -cp $HN HprofChain $D > $BASE/$RUN/dump-analysis.txt 2>&1
    echo "$(date) analysis rc=$? ; deleting dump" >> $BASE/batch.log
    rm -f "$D"
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-bl1-V3.pid
