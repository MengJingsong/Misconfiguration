#!/bin/bash
# B30 batch driver (S1s batch.sh, base dir and PID file changed): one run per spec line (VAR=value ...), sequential; a line "GOLDEN VAR=value ..." runs golden.sh,
# a line "MKDIAG i1|i2" runs mkdiag.sh. After each run its heap dump (if any) is recorded (size + sha256 prefix in
# deleted-dumps.txt) and deleted (amendment A1: no jhat;
# A3: its first-OOM thread stack is read by hprof-oome.py first). Stops on a STOP file. PID in /mydata/s4/DRIVER-B30.pid.
SPEC=$1; BASE=/mydata/jingsong-oom/B30
echo $$ > /mydata/s4/DRIVER-B30.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  case "$line" in
    GOLDEN*) env ${line#GOLDEN} bash $BASE/harness/golden.sh >> $BASE/batch.log 2>&1; echo "$(date) END $line" >> $BASE/batch.log; continue;;
    MKDIAG*) bash $BASE/harness/mkdiag.sh ${line#MKDIAG } >> $BASE/batch.log 2>&1; echo "$(date) END $line" >> $BASE/batch.log; continue;;
  esac
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  for d in $BASE/runs/$RUN/*.hprof; do
    [ -e "$d" ] || continue
    # amendment A3: the stack of the thread that threw the first OOM (fake OutOfMemoryError.<init> frame) before deletion
    python3 -I $BASE/harness/hprof-oome.py $d --all > $BASE/runs/$RUN/oome-thread.txt 2>&1
    echo "$RUN $(basename $d) size $(stat -c %s $d) sha256 $(sha256sum $d | cut -c1-16) deleted $(date '+%F %T')" >> $BASE/deleted-dumps.txt
    rm -f "$d"
  done
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-B30.pid
