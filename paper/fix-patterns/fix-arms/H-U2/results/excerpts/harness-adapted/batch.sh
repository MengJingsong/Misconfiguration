#!/bin/bash
# U2 batch driver: one run per spec line (VAR=value ...); sequential; stops on STOP file.
SPEC=$1; BASE=/mydata/jingsong-oom/a18-fx/H-U2
echo $$ > /mydata/s4/DRIVER-jingsong-a18fx-U2.pid
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  echo "$(date) END $line" >> $BASE/batch.log
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f /mydata/s4/DRIVER-jingsong-a18fx-U2.pid
