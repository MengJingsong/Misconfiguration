#!/bin/bash
# Stage-4 harness, order 169, unit tier (case file B2a-B2e). Runs on the node. Logs every command and its output.
# Usage: unit.sh [check]   ("check" = instrument known-answer check only)
set -u
O=/mydata/jingsong-cass-s4/o169; C=$O/src; H=$O/harness; U=$O/s3u; L=$O/logs/unit
mkdir -p $U/probe/classes $U/storage $U/logs $L
cd $C || exit 1
MOD=$(grep -v '^#' conf/jvm11-clients.options | grep -v '^$' | tr '\n' ' ')
CP="$U/probe/classes:build/classes/main:lib/*:build/lib/jars/*:conf"
OPTS="-Xmx6g -XX:MaxDirectMemorySize=6g -Dcassandra.storagedir=$U/storage -Dcassandra.logdir=$U/logs $MOD"
log(){ echo "[$(date -u +%FT%T.%3NZ)] $*" | tee -a $L/commands.log; }
none_left(){ if ps -eo pid,cmd | grep -E '[S]cratchCapProbe|[S]3RowWriterProbe'; then log "LEFTOVER PROCESS - stop"; exit 3; fi; }
u1(){ # name MiB [extra opts]
  local name=$1 mib=$2; shift 2
  log "RUN $name: java $OPTS $* -cp <cp> org.apache.cassandra.io.util.ScratchCapProbe $mib"
  java $OPTS "$@" -cp "$CP" org.apache.cassandra.io.util.ScratchCapProbe $mib > $L/$name.out 2>&1; echo "EXIT $?" >> $L/$name.out
  grep -E '^(RESULT|THROW|NO_THROW|PEAK|AFTER|BASELINE|EXIT)' $L/$name.out | sed "s/^/  $name: /" | tee -a $L/commands.log
  none_left
}
u2(){ # name N [extra opts]
  local name=$1 n=$2; shift 2
  rm -rf $U/out && mkdir -p $U/out/ks/t
  log "RUN $name: java $OPTS $* -cp <cp> S3RowWriterProbe $n $U/out/ks/t"
  java $OPTS "$@" -cp "$CP" S3RowWriterProbe $n $U/out/ks/t > $L/$name.out 2>&1; echo "EXIT $?" >> $L/$name.out
  ls -l $U/out/ks/t > $L/$name.ls 2>&1
  grep -E '^(RESULT|EXCEPTION|CAUSE|PEAK|AFTER|BASELINE|ADDED|EXIT)' $L/$name.out | sed "s/^/  $name: /" | tee -a $L/commands.log
  grep -c '' $L/$name.ls | sed "s/^/  $name: ls lines=/" | tee -a $L/commands.log
  rm -rf $U/out
  none_left
}
log "unit.sh start $* ; node $(hostname) $(uname -m) ; java $(java -version 2>&1 | head -1)"
log "javac probes"
javac -cp "build/classes/main:lib/*:build/lib/jars/*" -d $U/probe/classes $(find $H -name '*Probe.java') > $L/javac.out 2>&1; rc=$?
cat $L/javac.out | tee -a $L/commands.log; log "javac exit $rc"; [ $rc -eq 0 ] || exit 2
if [ "${1:-}" = check ]; then
  # Known-answer instrument check: 8 MiB aligned writes -> capacities 1 MiB,2,4,8; no throw; after close 128.
  u1 check-u1-8MiB 8
  # Known-answer instrument check for U2: tiny row, writer path works and a Data.db is produced.
  u2 check-u2-N3 3
  exit 0
fi
df -h /mydata | tee -a $L/commands.log; free -g | tee -a $L/commands.log
# B2e step 2: U1
u1 U1-1400 1400
u1 U1-2047 2047
u1 U1-2100 2100
# B2e step 3: U2
u2 U2-1400 1400
u2 U2-2046 2046
u2 U2-2049 2049
u2 U2-2240 2240
# B2e step 4: controls
u2 c1-U2-2240 2240 -Dcassandra.DOB_DOUBLING_THRESHOLD_MB=4096
u2 c2-U2-2240 2240 -Dcassandra.dob.allocate_type=ONHEAP -Xmx12g
u2 c3-U2-2240 2240 -XX:MaxDirectMemorySize=3g
u1 c1-U1-2100 2100 -Dcassandra.DOB_DOUBLING_THRESHOLD_MB=4096
log "unit.sh done"
