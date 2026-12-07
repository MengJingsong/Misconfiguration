#!/usr/bin/env bash
# Build the HBase CodeQL database (hbase-db) for capacity-enforcement-exp stage 1.
#
# Same method as build-hadoop-db.sh: trace a real Maven build of a local-disk copy of
# systems/hbase/source (apache/hbase @ rel/2.6.7) so every type resolves (including the
# generated protobuf and Jamon classes). Never build in the repository's copy.
#
# Built with -Dhadoop.profile=3.0: HBase 2.6 builds against Hadoop 2.10 by default, but
# the deployment this study pairs it with is Hadoop 3 (the official hbase-2.6.7-hadoop3
# binaries use the same profile; hadoop-three.version stays the pom's 3.4.3). The whole
# default reactor is built; stage-1 scope is applied by the queries (ifcheck/IfCheck.qll,
# inMainSource), so the database is reusable if the scope ever widens.
#
# Usage: build-hbase-db.sh            (env overrides below)
#   WORK           local work dir            (default /mydata/jingsong-s4/hbase-codeql)
#   CODEQL_DB_ROOT where hbase-db ends up    (default /proj/misconfiguration-PG0/codeql-dbs)
#   CODEQL_BIN     codeql executable         (default: codeql on PATH)
#   JAVA8_HOME     JDK 8 (HBase 2.6 compiles for 1.8)
#   MVN_THREADS    Maven -T value            (default 1C)
#   FORCE=1        replace an existing $CODEQL_DB_ROOT/hbase-db
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="${HBASE_SRC:-$REPO_ROOT/systems/hbase/source}"
WORK="${WORK:-/mydata/jingsong-s4/hbase-codeql}"
DB_ROOT="${CODEQL_DB_ROOT:-/proj/misconfiguration-PG0/codeql-dbs}"
CODEQL="${CODEQL_BIN:-codeql}"
JAVA8_HOME="${JAVA8_HOME:-/usr/lib/jvm/java-8-openjdk-amd64}"
MVN_THREADS="${MVN_THREADS:-1C}"

[ -f "$SRC/pom.xml" ] || { echo "no HBase source at $SRC" >&2; exit 1; }
grep -q '<revision>2.6.7</revision>' "$SRC/pom.xml" || { echo "$SRC is not HBase 2.6.7" >&2; exit 1; }
[ -x "$JAVA8_HOME/bin/javac" ] || { echo "no JDK 8 at $JAVA8_HOME (apt install openjdk-8-jdk-headless)" >&2; exit 1; }
command -v mvn >/dev/null || { echo "mvn not found (apt install maven)" >&2; exit 1; }
command -v "$CODEQL" >/dev/null || { echo "codeql not found; export PATH=/proj/misconfiguration-PG0/tools/codeql:\$PATH" >&2; exit 1; }
if [ -e "$DB_ROOT/hbase-db" ] && [ "${FORCE:-0}" != 1 ]; then
  echo "$DB_ROOT/hbase-db exists; set FORCE=1 to replace it" >&2; exit 1
fi

mkdir -p "$WORK"
echo "== copying source to $WORK/src"
rsync -a --delete "$SRC/" "$WORK/src/"

export JAVA_HOME="$JAVA8_HOME"
export PATH="$JAVA_HOME/bin:$PATH"
MVN_CMD="mvn -B -e -T $MVN_THREADS -Dhadoop.profile=3.0 -DskipTests -Dmaven.javadoc.skip=true -Denforcer.skip=false clean install"
echo "== codeql database create (build: $MVN_CMD)"
"$CODEQL" database create "$WORK/hbase-db" --overwrite --language=java \
  --source-root "$WORK/src" --threads=0 --command="$MVN_CMD"

echo "== copying database to $DB_ROOT/hbase-db"
rm -rf "$DB_ROOT/hbase-db.tmp"
rsync -a "$WORK/hbase-db/" "$DB_ROOT/hbase-db.tmp/"
rm -rf "$DB_ROOT/hbase-db"
mv "$DB_ROOT/hbase-db.tmp" "$DB_ROOT/hbase-db"
echo "== done: $DB_ROOT/hbase-db"
