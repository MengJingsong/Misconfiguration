#!/usr/bin/env bash
# Set up one node for Jingsong's HBase stage 4 (environment.md §1-3): JDK 8 + Maven if absent, copy the pinned source
# to /mydata/jingsong-s4-hbase/hbase-base (skipped if `copy-source.sh <node>:<that dir>` already put it there), full
# build `clean install` + assembly tarball (never resumed with -rf), unpack the tarball to
# /mydata/jingsong-s4-hbase/hbase-2.6.7. Holds the node lock /mydata/s4/NODE-LOCK while it runs; exits if it is held.
# Usage (on the node): setup-node.sh      Log: /mydata/jingsong-s4-hbase/build-base-full.log
#   HADOOP_PROFILE=3.0 (default: owner decision 2026-12-07, as the official -hadoop3 binaries and stage 1's CodeQL build)
#   HADOOP_PROFILE=2.0 (the pom's default profile, Hadoop 2.10.2: no -Dhadoop.profile is passed)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=/mydata/jingsong-s4-hbase
JDK=/usr/lib/jvm/java-8-openjdk-amd64
LOCK=/mydata/s4/NODE-LOCK
PROFILE=${HADOOP_PROFILE:-3.0}
case $PROFILE in 3.0) PARGS=(-Dhadoop.profile=3.0) ;; 2.0) PARGS=() ;; *) echo "HADOOP_PROFILE must be 3.0 or 2.0" >&2; exit 1 ;; esac
[ -w /mydata/s4 ] || { sudo mkdir -p /mydata/s4 && sudo chown "$(id -un):$(id -gn)" /mydata/s4; }
mkdir "$LOCK" 2>/dev/null || { echo "node lock $LOCK is held: $(cat "$LOCK/owner" 2>/dev/null)" >&2; exit 2; }
trap 'rm -rf "$LOCK"' EXIT
echo "jingsong-hbase-s4-setup $(date)" > "$LOCK/owner"
if [ ! -x "$JDK/bin/javac" ] || ! command -v mvn >/dev/null; then
  sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openjdk-8-jdk maven
fi
[ -w "$ROOT" ] || { sudo mkdir -p "$ROOT" && sudo chown "$(id -un):$(id -gn)" "$ROOT"; }
[ -d "$ROOT/hbase-base" ] || "$HERE/copy-source.sh" "$ROOT/hbase-base"
[ "$(git -C "$ROOT/hbase-base" describe --tags)" = rel/2.6.7 ] || { echo "$ROOT/hbase-base is not a rel/2.6.7 baseline" >&2; exit 1; }
cd "$ROOT/hbase-base"
export JAVA_HOME=$JDK
start=$(date +%s)
rc=0
mvn -B clean install -DskipTests -Dmaven.javadoc.skip=true "${PARGS[@]}" -T 8 assembly:single > "$ROOT/build-base-full.log" 2>&1 || rc=$?
echo "build exit $rc in $(( $(date +%s) - start )) s (hadoop.profile=$PROFILE, $(date))" | tee "$ROOT/build-base-full.time"
[ "$rc" -eq 0 ] || exit "$rc"
TB=$ROOT/hbase-base/hbase-assembly/target/hbase-2.6.7-bin.tar.gz
rm -rf "$ROOT/hbase-2.6.7" && tar -C "$ROOT" -xzf "$TB"
ls -l "$ROOT"/hbase-base/hbase-assembly/target/*.tar.gz
"$ROOT/hbase-2.6.7/bin/hbase" version 2>&1 | grep -m1 '^HBase '
