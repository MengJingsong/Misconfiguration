#!/bin/bash
# B32-shipped batch driver (copy of the 2 GiB arm's batch.sh; only change: KR=/mydata/jingsong-oom/kerberos-shipped, BASE=$KR/B32).
# Original: (adapted from the C1 Kerberos arm's batch.sh): one run per spec line (VAR=value ...),
# sequential; stops on the STOP file. Starts the kit's KDC once (idempotent) before the first run and leaves it running
# (stop-all.sh ends it). After each run with an OOM heap dump: dump-analyze.sh (stage 2, unchanged) -> <run>/dump-analysis.txt.
export KR=/mydata/jingsong-oom/kerberos-shipped
SPEC=$1; BASE=$KR/B32; RD0=${RUNS_DIR:-$BASE/runs}   # RUNS_DIR passes through to run.sh
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
echo $$ > $BASE/driver.pid
$K/start-kdc.sh >> $BASE/batch.log 2>&1 || { echo "$(date) KDC start failed" >> $BASE/batch.log; rm -f $BASE/driver.pid; exit 1; }
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  [ -e $BASE/STOP ] && { echo "$(date) STOP file, ending" >> $BASE/batch.log; break; }
  echo "$(date) START $line" >> $BASE/batch.log
  env $line bash $BASE/harness/run.sh >> $BASE/batch.log 2>&1
  echo "$(date) END $line rc=$?" >> $BASE/batch.log
  RUN=$(echo "$line" | grep -oE 'RUN=[^ ]+' | cut -d= -f2)
  D=$(ls $RD0/$RUN/java_pid*.hprof 2>/dev/null | head -1)
  if [ -n "$D" ]; then bash $BASE/harness/dump-analyze.sh $D $RD0/$RUN/dump-analysis.txt >> $BASE/batch.log 2>&1
    echo "$(date) DUMP-ANALYZED $RUN" >> $BASE/batch.log; fi
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f $BASE/driver.pid
