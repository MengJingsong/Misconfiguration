#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A4) for hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous, order 21.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|run
#   precheck: copies the test class into the per-case source copy, creates the two dictionary resources (B2c),
#             test-compiles the zstd module (no reading).
#   run:      runs each test method in its own surefire fork (B2e), copies outputs to $U.
# Everything is logged to $U/unit-run-<mode>.log.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1
H=$B/harness
SRC=$B/src; U=$B/unit; mkdir -p "$U"
MOD=hbase-compression/hbase-compression-zstd
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o21 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o21: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
T=$SRC/$MOD/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestDictionaryCacheMaxSize.java
RES=$SRC/$MOD/src/test/resources
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/TestDictionaryCacheMaxSize.java" "$T"
    mkdir -p "$RES/dictcap"
    mk() { cp "$RES/zstd.test.dict" "$RES/dictcap/$1"; head -c $(( $2 - 112640 )) /dev/urandom >> "$RES/dictcap/$1"; stat -c '%n %s' "$RES/dictcap/$1"; }
    stat -c '%n %s' "$RES/zstd.test.dict"
    mk dictcap-4m.dict 4194304
    mk dictcap-16m.dict 16777216
    od -A d -t x1 -N 8 "$RES/dictcap/dictcap-4m.dict"; od -A d -t x1 -N 8 "$RES/dictcap/dictcap-16m.dict"
    md5sum "$T" "$H/TestDictionaryCacheMaxSize.java" "$RES"/dictcap/*
    cd "$SRC" && git status --short
    run mvn -B -pl $MOD test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1
    grep -E 'BUILD|ERROR|SUCCESS|FAIL' "$U/precheck-test-compile.log" | tail -8
    ls -la "$SRC/$MOD/target/test-classes/dictcap/"
    ;;
  run)
    cmp "$H/TestDictionaryCacheMaxSize.java" "$T" || { echo "test class copy differs"; exit 4; }
    md5sum "$T" "$RES"/dictcap/*
    cd "$SRC"
    for m in testA_boundary testB_firstConfFreezesLimit testC_withinLimitRetained testE_defaultRejects testD_closureControl; do
      rm -f $MOD/target/surefire-reports/*TestDictionaryCacheMaxSize*
      echo "--- $m start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl $MOD test -Dtest="TestDictionaryCacheMaxSize#$m" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$m.log" 2>&1
      echo "--- $m end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$m.log" | head -12
      mkdir -p "$U/$m"
      cp $MOD/target/surefire-reports/*TestDictionaryCacheMaxSize* "$U/$m/" 2>/dev/null
      ls -la "$U/$m"
      grep -h 'DICTCAP' "$U/$m"/*-output.txt > "$U/unit-$m.txt" 2>/dev/null
      grep -h 'Loaded dictionary\|too large' "$U/$m"/*-output.txt | cut -c1-300 > "$U/log-$m.txt" 2>/dev/null
      grep -h 'Tests run:' "$U/$m"/*TestDictionaryCacheMaxSize.txt > "$U/counts-$m.txt" 2>/dev/null
      cat "$U/unit-$m.txt" "$U/counts-$m.txt"
    done
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
