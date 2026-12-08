#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A4) for hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous, order 31.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|run
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the probe with surefire (online Maven, -Dhadoop.profile=3.0, -PrunMediumTests as filed; the fork's
#             argLine as the pom's with -Xms = -Xmx = 2200m and -XX:+UseG1GC added, A1), copies the outputs to $U.
# Everything is logged to $U/unit-run-<mode>.log.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2-run1
H=$R/harness
SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o31 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o31: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestLruCacheCapVerification
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/$CLS.java
ARGLINE="-enableassertions -Dhbase.build.id=o31 -Xmx2200m -Xms2200m -XX:+UseG1GC -Djava.security.egd=file:/dev/./urandom -Djava.net.preferIPv4Stack=true -Djava.awt.headless=true -Djdk.net.URLClassPath.disableClassPathURLCheck=true -Dorg.apache.hbase.thirdparty.io.netty.leakDetection.level=advanced -Dio.netty.eventLoopThreads=3"
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H"/*.java
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  run)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    for REP in 1 2 3; do   # B2e step 3: the whole run 3 times
      rm -rf hbase-server/target/surefire-reports
      echo "--- rep $REP hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -PrunMediumTests -Dtest="$CLS" -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m \
          "-Dhbase-surefire.argLine=$ARGLINE" -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false \
          > "$U/mvn-rep$REP.log" 2>&1
      echo "--- rep $REP hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-rep$REP.log" | head -12
      cp hbase-server/target/surefire-reports/*"$CLS"-output.txt "$U/output-rep$REP.txt" 2>/dev/null
      cp hbase-server/target/surefire-reports/*"$CLS".txt "$U/surefire-rep$REP.txt" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$U/TEST-rep$REP.xml" 2>/dev/null
      grep -hE '^(ENV|READING|WARMUP|DONE|SHUTDOWN_NPE)' "$U/output-rep$REP.txt" > "$U/lines-rep$REP.txt" 2>/dev/null
      wc -l "$U/lines-rep$REP.txt"
      echo "--- surefire counts rep $REP"; grep -h 'Tests run:' "$U/surefire-rep$REP.txt"
      echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    done
    ls -la "$U"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
