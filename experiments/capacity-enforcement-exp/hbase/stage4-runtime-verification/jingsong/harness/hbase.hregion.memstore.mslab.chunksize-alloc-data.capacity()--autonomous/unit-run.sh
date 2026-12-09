#!/usr/bin/env bash
# Unit tier runner (B2e as amended, A1-A4). Usage: unit-run.sh instcheck|run1   (on pc91, after unit-build.sh)
set -uo pipefail
MODE=${1:?instcheck|run1}
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
OUT=$RUN/unit/$MODE; mkdir -p "$OUT"
cd "$RUN/src"
CP="hbase-server/target/test-classes:hbase-server/target/classes:$(cat "$RUN/cp.txt")"
probe() { # tag args...
  local tag=$1; shift
  echo "=== $(date '+%F %T %Z') epoch=$(date +%s) RUN $tag: java -Xms512m -Xmx512m MslabChunkProbe $*"
  java -Xms512m -Xmx512m -cp "$CP" org.apache.hadoop.hbase.regionserver.MslabChunkProbe "$@" "$OUT" "$tag" \
    > "$OUT/$tag.out" 2> "$OUT/$tag.err"
  echo "rc=$? tag=$tag"; grep -E '^(START|WARMUP|LIVEHEAP|RESULT|AFTERCLOSE|END)' "$OUT/$tag.out"
}
if [ "$MODE" = instcheck ]; then
  probe IF1 fill 131072 32768 1000 20000
  probe IP1 fill 131072 32768 1000 1
  probe IL0 loop 131072 131072 131068 1
  probe IL1 loop 131072 131072 131070 1
  probe IL2 loop 131072 131072 131073 1
else
  probe F1 fill 65536 32768 1000 65536
  probe F2 fill 2097152 32768 1000 65536
  probe F3 fill 8388608 32768 1000 65536
  probe F4 fill 2097152 32768 1000 16384
  probe P1 fill 65536 32768 1000 1
  probe P2 fill 2097152 32768 1000 1
  probe P3 fill 8388608 32768 1000 1
  for L in 65532 65533 65534 65536 65537; do probe L$L loop 65536 65536 $L 1; done
  probe LCTL loop 65536 32768 65534 1
fi
echo "=== jps after unit $MODE:"; jps -l | grep -v 'sun.tools.jps' || true
ps -eo user,pid,cmd | awk '$1=="'"$USER"'" && /MslabChunkProbe/ && !/awk/' || true
echo UNIT-DONE $MODE
