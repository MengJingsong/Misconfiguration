#!/usr/bin/env bash
# Unit tier runner (B2e as amended, A1-A3). Usage: unit-run.sh instcheck|run1   (on pc75, after unit-build.sh)
set -uo pipefail
MODE=${1:?instcheck|run1}
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
OUT=$RUN/unit/$MODE; mkdir -p "$OUT"
cd "$RUN/src"
CP="hbase-server/target/test-classes:hbase-server/target/classes:$(cat "$RUN/cp.txt")"
probe() { # tag knob cells flushBytes
  local tag=$1; shift
  echo "=== $(date '+%F %T %Z') epoch=$(date +%s) RUN $tag: java -Xms1g -Xmx1g MslabMaxAllocProbe $tag $*"
  java -Xms1g -Xmx1g -cp "$CP" org.apache.hadoop.hbase.regionserver.MslabMaxAllocProbe "$tag" "$@" "$OUT" \
    > "$OUT/$tag.out" 2> "$OUT/$tag.err"
  echo "rc=$? tag=$tag"; grep -E '^(START|WARMUP|LIVEHEAP|RESULT|REJECT|AFTERFLUSH|END)' "$OUT/$tag.out"
}
if [ "$MODE" = instcheck ]; then
  probe IK262144 262144 300 0
  probe IK4096 4096 300 0
  probe IKOFF off 300 0
  probe IPC 4096 400 10485760
  probe IK4194304 4194304 300 0
else
  probe K262144 262144 1000 0
  probe K102432 102432 1000 0
  probe K102431 102431 1000 0
  probe K4096 4096 1000 0
  probe KOFF off 1000 0
  probe K4194304 4194304 1000 0
  probe N500 262144 500 0
  probe N2000 262144 2000 0
  probe PC 4096 1000 33554432
  # B2e step 4: the knob sweep once more (recorded only)
  probe R262144 262144 1000 0
  probe R102432 102432 1000 0
  probe R102431 102431 1000 0
  probe R4096 4096 1000 0
  probe ROFF off 1000 0
fi
echo "=== jps after unit $MODE:"; jps -l | grep -v 'sun.tools.jps' || true
ps -eo user,pid,cmd | awk '$1=="'"$USER"'" && /MslabMaxAllocProbe/ && !/awk/' || true
echo UNIT-DONE $MODE
