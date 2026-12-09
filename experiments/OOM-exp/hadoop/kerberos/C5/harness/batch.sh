#!/bin/bash
# C5 Kerberos arm batch driver (adapted from the B32 Kerberos arm's batch.sh): one run per spec line (VAR=value ...),
# sequential; stops on the STOP file. Starts the kit's KDC once (idempotent) before the first run and leaves it running
# (stop-all.sh ends it). After each run, every heap dump of the run (OOM dump java_pid*.hprof, end-of-R r-end.hprof,
# K-NOCRED nocred-live.hprof) is analysed by stage 2's unchanged dump-analyze.sh -> <run>/dump-analysis-<dump>.txt (stage 2's
# naming); the dumps stay on the node.
SPEC=$1; BASE=/mydata/jingsong-oom/kerberos/C5; RD0=${RUNS_DIR:-$BASE/runs}   # RUNS_DIR passes through to run.sh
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
  for D in $RD0/$RUN/*.hprof; do
    [ -e "$D" ] || continue
    bash $BASE/harness/dump-analyze.sh $D $RD0/$RUN/dump-analysis-$(basename $D .hprof).txt >> $BASE/batch.log 2>&1
    echo "$(date) DUMP-ANALYZED $RUN $(basename $D)" >> $BASE/batch.log
  done
done < $SPEC
echo "$(date) BATCH DONE $SPEC" >> $BASE/batch.log
rm -f $BASE/driver.pid
