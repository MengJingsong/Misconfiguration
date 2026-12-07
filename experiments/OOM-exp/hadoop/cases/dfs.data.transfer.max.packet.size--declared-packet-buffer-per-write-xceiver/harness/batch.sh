#!/bin/bash
# C5 batch driver: one run per spec line (VAR=value ...), sequential; after each run analyse and delete any heap dump;
# stops on the STOP file. PID in /mydata/s4/DRIVER-jingsong-C5.pid.
SPEC=$1; BASE=/mydata/jingsong-oom/C5
echo $$ > /mydata/s4/DRIVER-jingsong-C5.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2); R=$BASE/runs/$RUN
  for d in $R/*.hprof; do
    [ -e "$d" ] || continue
    A=$R/dump-analysis-$(basename $d .hprof).txt
    bash $BASE/harness/dump-analyze.sh $d $A >> $BASE/batch.log 2>&1
    echo "$RUN $(basename $d) $(head -1 $A)" >> $BASE/deleted-dumps.txt
    rm -f $d
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-jingsong-C5.pid
