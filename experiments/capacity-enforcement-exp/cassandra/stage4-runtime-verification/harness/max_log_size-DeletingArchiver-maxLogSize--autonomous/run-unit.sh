#!/usr/bin/env bash
# Stage-4 unit tier (B2) for max_log_size-DeletingArchiver-maxLogSize--autonomous, order 57.
# Reviewed 2026-11-25 (ms0640): ant build-test first (S4-A8).
# Runs on the run node. Usage: run-unit.sh <W> <RUNDIR> <harness-dir>
# Logs every command and its output to $RUNDIR/unit/command.log; stops at the first failed step.
set -euo pipefail
W=${1:?W}; RUN=${2:?RUNDIR}; H=${3:?harness}
U=$RUN/unit; mkdir -p "$U"
exec > >(tee -a "$U/command.log") 2>&1
set -x
date -u +%FT%TZ; date +%s%3N
cd "$W"
java -version; ant -version; uname -a
# S4-A8: build check (incremental) before the test file is added
ant build-test </dev/null > "$U/build-test.log" 2>&1 || { tail -40 "$U/build-test.log"; echo "build-test FAILED"; exit 1; }
tail -3 "$U/build-test.log"
BASE=$W/build/o57-unit; mkdir -p "$BASE"
cp "$H/MaxLogSizeCapTest.java" test/unit/org/apache/cassandra/utils/binlog/MaxLogSizeCapTest.java
grep -q 'org.apache.cassandra.utils.binlog.DeletingArchiver' test/conf/logback-test.xml || \
  sed -i 's#<logger name="org.apache.hadoop" level="WARN"/>#<logger name="org.apache.hadoop" level="WARN"/>\n  <logger name="org.apache.cassandra.utils.binlog.DeletingArchiver" level="DEBUG"/>#' test/conf/logback-test.xml
grep -n DeletingArchiver test/conf/logback-test.xml
git status --short

collect() {  # $1 = label
  mkdir -p "$U/$1"
  find build/test/logs -name '*MaxLogSizeCapTest*' -exec cp {} "$U/$1/" \; -exec rm -f {} \;
  find build/test/output -name 'TEST-*MaxLogSizeCapTest*' -exec cp {} "$U/$1/" \; -exec rm -f {} \;
  ls -l "$U/$1"
}

T=org.apache.cassandra.utils.binlog.MaxLogSizeCapTest
# step 2: U1
ant testsome -Dtest.name=$T -Dtest.methods=u1_M1048575,u1_M5MiB,u1_M10_5MiB,u1_M100MiB -Dcap.base="$BASE" \
    -Dtest.jvm.args="-Dcap.base=$BASE" </dev/null > "$U/ant-u1.log" 2>&1 || { tail -40 "$U/ant-u1.log"; echo "U1 ant FAILED"; collect u1; exit 1; }
tail -15 "$U/ant-u1.log"; collect u1

# du sampler for U2 (every 1 s)
( while true; do for d in "$BASE"/u2_*; do [ -d "$d" ] && echo "$(date +%s%3N),$(basename $d),$(du -sB1 --apparent-size "$d" | cut -f1),$(du -sB1 "$d" | cut -f1)"; done; sleep 1; done ) > "$U/du.csv" 2>/dev/null &
DUPID=$!
trap 'kill $DUPID 2>/dev/null || true' EXIT

# step 3: calibration
ant testsome -Dtest.name=$T -Dtest.methods=u2_calibrate -Dtest.jvm.args="-Dcap.base=$BASE" </dev/null > "$U/ant-u2_calibrate.log" 2>&1 || { tail -40 "$U/ant-u2_calibrate.log"; echo "calibrate FAILED"; collect u2_calibrate; exit 1; }
tail -8 "$U/ant-u2_calibrate.log"; collect u2_calibrate
grep -h 'rolled file size' "$U"/u2_calibrate/*.log | sed 's/.*rolled file size //' | sort | uniq -c | sort -rn | tee "$U/calibration-sizes.txt"
NROLL=$(grep -h 'rolled file size' "$U"/u2_calibrate/*.log | wc -l)
[ "$NROLL" -ge 5 ] || { echo "calibration: only $NROLL releases: inconclusive per B2g, stop"; exit 1; }
S=$(head -1 "$U/calibration-sizes.txt" | awk '{print $2}')
echo "S=$S" | tee "$U/S.txt"

# step 4: capped runs, one JVM each
for m in u2_half u2_1_5 u2_3_5; do
  ant testsome -Dtest.name=$T -Dtest.methods=$m -Dtest.jvm.args="-Dcap.base=$BASE -Dcap.S=$S" </dev/null > "$U/ant-$m.log" 2>&1 || { tail -40 "$U/ant-$m.log"; echo "$m FAILED"; collect $m; exit 1; }
  tail -8 "$U/ant-$m.log"; collect $m
done
kill $DUPID || true
sleep 1
# summaries
for d in "$U"/u1 "$U"/u2_*; do grep -h -E '^(U1|U2END|U2BEGIN)|^ *\[junit\] (U1|U2END)' "$d"/*.xml 2>/dev/null | sed 's/^ *//' ; done > "$U/summary-lines.txt" || true
du -sh "$BASE"/* || true
# step 5: delete test directories (sizes recorded above)
rm -rf "$BASE"
git -C "$W" status --short
date -u +%FT%TZ
echo UNIT DONE
