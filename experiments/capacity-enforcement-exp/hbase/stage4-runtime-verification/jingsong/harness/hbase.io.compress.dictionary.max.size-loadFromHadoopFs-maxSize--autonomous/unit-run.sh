#!/usr/bin/env bash
# Unit tier (B2, amended A1-A3) for hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.
# Runs ON the node pc99. Usage: unit-run.sh prep | run
#   prep : distribution copy, files (B2c, B3c dictionaries), classpath, compile, instrument self-test (before the freeze)
#   run  : U1-U9 and two repeats of U1-U7 (B2e), each a fresh JVM; outputs $R/unit/U<n>[.r<k>].out
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME || true
R=/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize-run1
H=$R/hbase
U=$R/unit
D=$R/dict
LOG=$R/logs-unit
mkdir -p "$U" "$D" "$LOG" "$R/probe"
log() { echo "[$(date '+%F %T %Z')] $*"; }

case "${1:-}" in
prep)
  exec > >(tee -a "$LOG/prep.log") 2>&1
  log "host $(hostname -s) kernel $(uname -r)"; java -version 2>&1
  if [ ! -x "$H/bin/hbase" ]; then
    log "copy distribution"; cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
  fi
  [ -d "$R/conf" ] || cp -r "$H/conf" "$R/conf"
  export HBASE_CONF_DIR=$R/conf
  log "hbase version"; "$H/bin/hbase" version 2>&1 | head -3
  # internal (unshaded) classpath of the built distribution: conf, log4j binding, every top-level lib jar
  CP="$R/conf:$(ls "$H"/lib/client-facing-thirdparty/*.jar "$H"/lib/*.jar | tr '\n' ':')"
  echo "$CP" > "$R/probe/cp.txt"
  log "classpath entries: $(echo "$CP" | tr ':' '\n' | wc -l); zstd/common jars:"
  echo "$CP" | tr ':' '\n' | grep -E 'hbase-common-2.6.7.jar|hbase-compression-zstd|zstd-jni|hadoop-common-3' || true
  log "files (B2c)"
  for nb in f1M:1048576 f10M:10485760 f10M1:10485761 f64M:67108864 f512M:536870912 warm:4096; do
    n=${nb%%:*}; b=${nb#*:}
    [ "$(stat -c %s "$U/$n" 2>/dev/null || echo 0)" = "$b" ] || head -c "$b" /dev/urandom > "$U/$n"
    echo "$n $(stat -c %s "$U/$n")"
  done
  log "dictionaries (B3c, A1 path)"
  SD=$R/src/hbase-compression/hbase-compression-zstd/src/test/resources/zstd.test.dict
  cp "$SD" "$D/small"
  cp "$SD" "$D/dict64M"; head -c $((67108864-112640)) /dev/urandom >> "$D/dict64M"
  head -c 4096 /dev/urandom > "$D/warm"
  stat -c '%n %s' "$D/small" "$D/dict64M" "$D/warm"
  od -A d -t x1 -N 8 "$D/dict64M"
  cmp -n 112640 "$SD" "$D/dict64M" && echo "dict64M prefix == zstd.test.dict"
  log "compile probe"
  cp /dev/stdin "$R/probe/DictCapProbe.java" < "$R/harness/DictCapProbe.java"
  javac -cp "$CP" -d "$R/probe" "$R/probe/DictCapProbe.java"
  log "instrument self-test (known answer: alloc 1048592 B, retained ~1048592 B), 3 times"
  for i in 1 2 3; do
    java -Xms384m -Xmx384m -XX:+UseParallelGC -Dwarm="$U/warm" -cp "$CP:$R/probe" DictCapProbe selftest "$U/warm" unset 2>&1 | grep -E 'PROBE|WARMUP|SELFTEST'
  done
  log "prep done"
  ;;
run)
  exec > >(tee -a "$LOG/run.log") 2>&1
  export HBASE_CONF_DIR=$R/conf
  CP="$(cat "$R/probe/cp.txt")"
  J="java -Xms384m -Xmx384m -XX:+UseParallelGC -Dwarm=$U/warm -cp $CP:$R/probe DictCapProbe"
  runone() { # name args...
    local name=$1; shift
    log "$name: DictCapProbe $*"
    $J "$@" > "$U/$name.out" 2>&1 || echo "EXIT $?" >> "$U/$name.out"
    grep -E '^(PROBE|WARMUP|RESULT|ALLOC|RETAINED|CONTAINS|ROUNDTRIP|EXIT)' "$U/$name.out" | cut -c1-400
  }
  for rep in "" .r2 .r3; do
    runone "U1$rep" one "$U/f10M" unset
    runone "U2$rep" one "$U/f10M1" unset
    runone "U3$rep" one "$U/f64M" unset
    runone "U4$rep" one "$U/f512M" unset
    runone "U5$rep" one "$U/f64M" 67108864
    runone "U6$rep" one "$U/f64M" 67108863
    runone "U7$rep" one "$U/f512M" 1073741824
    if [ -z "$rep" ]; then
      runone U8 two "$U/f1M" unset "$U/f64M"
      runone U9 zstd "$D/dict64M" 134217728
    fi
  done
  log "run done"
  ;;
*) echo "usage: $0 prep|run" >&2; exit 2 ;;
esac
