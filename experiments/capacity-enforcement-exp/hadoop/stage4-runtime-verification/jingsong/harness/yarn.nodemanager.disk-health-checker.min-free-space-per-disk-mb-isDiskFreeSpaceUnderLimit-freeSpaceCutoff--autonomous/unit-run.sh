#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A3 of 2026-12-05) for order 61 on pc72. Usage: unit-run.sh [--compile-only]
# Dedicated 2 GiB ext2 (-m 0) loop filesystem at $R/umnt (case-notes env. lesson 11). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
T=org/apache/hadoop/yarn/server/nodemanager
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestFreeSpaceCutoffVerify.java" "$MOD/src/test/java/$T/TestFreeSpaceCutoffVerify.java"
md5sum "$H/TestFreeSpaceCutoffVerify.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
# Loop filesystem
IMG=$R/u.img; MNT=$R/umnt
mountpoint -q "$MNT" && { log "FAIL: $MNT already mounted"; exit 2; }
rm -f "$IMG"; mkdir -p "$MNT"
log "truncate -s 2G $IMG; mkfs.ext2 -F -q -m 0 $IMG; sudo mount -o loop $IMG $MNT"
truncate -s 2G "$IMG" && mkfs.ext2 -F -q -m 0 "$IMG" && sudo mount -o loop "$IMG" "$MNT" && sudo chown "$(id -un):$(id -gn)" "$MNT" || { log "FAIL: loop fs"; exit 2; }
losetup -j "$IMG"
findmnt -no SOURCE,FSTYPE,OPTIONS "$MNT"
df -B1 --output=size,used,avail "$MNT"; stat -f -c 'statfs: bsize=%S blocks=%b bfree=%f bavail=%a' "$MNT"
mkdir -p "$MNT/t"
log "mvn -B test -Dtest=TestFreeSpaceCutoffVerify argLine='-Xmx1g -Dverify.dir=$MNT/t'"
timeout 1200 mvn -B test -Dtest=TestFreeSpaceCutoffVerify \
  -Dmaven-surefire-plugin.argLine="-Xmx1g -Dverify.dir=$MNT/t" > "$L/mvn-TestFreeSpaceCutoffVerify.log" 2>&1
log "mvn rc=$? (surefire counts decide)"
SR=target/surefire-reports/org.apache.hadoop.yarn.server.nodemanager.TestFreeSpaceCutoffVerify
cp "$SR.txt" "$L/TestFreeSpaceCutoffVerify.txt" 2>/dev/null
cp "$SR-output.txt" "$L/TestFreeSpaceCutoffVerify-output.txt" 2>/dev/null
grep -h "Tests run:" "$L/TestFreeSpaceCutoffVerify.txt"
grep -h '^FSV' "$L/TestFreeSpaceCutoffVerify-output.txt" | tee "$L/fsv-lines.txt"
grep -h 'free space below limit\|used space above\|removing from list\|passed disk check' "$L/TestFreeSpaceCutoffVerify-output.txt" | head -40 > "$L/dc-log-lines.txt"
df -B1 --output=size,used,avail "$MNT"; ls -la "$MNT/t"
log "unmount and detach"
sudo umount "$MNT"; rm -f "$IMG"
losetup -j "$IMG" | sed 's/^/still attached: /'
ps -eo pid,args | grep '[s]urefire' | grep -c freeSpaceCutoff-run1 | sed 's/^/surefire JVMs left: /'
python3 -I "$H/unit-eval.py" "$L/fsv-lines.txt" "$L/TestFreeSpaceCutoffVerify.txt" | tee "$L/unit-eval.txt"
log "unit-run end"
