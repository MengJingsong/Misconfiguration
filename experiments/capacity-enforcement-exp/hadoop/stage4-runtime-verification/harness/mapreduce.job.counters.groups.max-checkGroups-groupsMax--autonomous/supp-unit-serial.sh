#!/usr/bin/env bash
# Supplementary unit replicates with -XX:+UseSerialGC after run 1 (noise estimate for the self-check; not used for any row). Usage: supp-unit.sh <R>
set -u
R=${1:?R}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
cd $R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
OUT=$R/logs/unit-supp-serial; mkdir -p $OUT; BIN=$R/counters-2000.bin
arm(){ local name=$1; shift; rm -rf target/surefire-reports
  env "$@" timeout 900 mvn -B -o test -Dtest=TestGroupsMaxProbe -Dmaven-surefire-plugin.argLine='-Xmx2048m -XX:+UseSerialGC' > $OUT/mvn-$name.log 2>&1
  echo "[$(date '+%T %Z')] $name $(grep -E 'Tests run:.*Fail' $OUT/mvn-$name.log | tail -1 | sed 's/.*Tests/Tests/') :: $(grep -h 'heapDelta' target/surefire-reports/*TestGroupsMaxProbe-output.txt)"; }
env PROBE_MODE=write PROBE_GMAX=5000 PROBE_G=2000 PROBE_FILE=$BIN timeout 600 mvn -B -o test -Dtest='TestGroupsMaxProbe#readFieldsPath' > $OUT/mvn-W.log 2>&1
for r in 1; do
  arm U50-r$r  PROBE_GMAX=50  PROBE_G=2000 PROBE_K=2000 PROBE_CMAX=1000000 PROBE_FILE=$BIN
  arm U500-r$r PROBE_GMAX=500 PROBE_G=2000 PROBE_K=800  PROBE_CMAX=1000000 PROBE_FILE=$BIN
done
arm CB-r1 PROBE_GMAX=5000 PROBE_G=2000 PROBE_K=200 PROBE_CMAX=100
arm U10-r1 PROBE_GMAX=10 PROBE_G=2000 PROBE_K=2000 PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm U5000-r1 PROBE_GMAX=5000 PROBE_G=2000 PROBE_K=200 PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm CA50-r1 PROBE_GMAX=50 PROBE_G=30 PROBE_K=10000 PROBE_CMAX=1000000
rm -f $BIN
