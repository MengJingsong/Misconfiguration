#!/usr/bin/env bash
# BL2a, SpotBugs part (DESIGN.md §5.1, amendment 1 in §9): SpotBugs with its default detectors and default threshold
# on the main-code jars of each system's official binary release; every other jar of the release is the auxiliary
# classpath.
#
#   bl2a-spotbugs.sh <work-dir> <system>      # <work-dir> holds spotbugs-<ver>/ and bin/<system>/ (extracted release)
#
# Main-code jars (fixed rule): the project's own jars, without *-tests jars, integration-test, example and
# documentation-only modules, and generated protocol jars:
#   hadoop     share/hadoop/{common,hdfs,mapreduce,yarn}/hadoop-*.jar (top level of each directory)
#   hbase      lib/hbase-*.jar except hbase-it, hbase-protocol-shaded, hbase-shaded-*, hbase-resource-bundle,
#              hbase-annotations, hbase-testing-util, hbase-external-blockcache-tests
#   cassandra  lib/apache-cassandra-<ver>.jar
set -euo pipefail
W=$(readlink -f "$1"); S=$2
SB=$(ls -d "$W"/spotbugs-*/ | head -1)
B="$W/bin/$S"; O="$W/out"; mkdir -p "$O"
case $S in
  hadoop)    find "$B"/share/hadoop/{common,hdfs,mapreduce,yarn} -maxdepth 1 -name 'hadoop-*.jar' \
               ! -name '*-tests.jar' ! -name '*-test-*' ! -name '*examples*' | sort > "$O/$S-jars.txt" ;;
  hbase)     find "$B"/lib -maxdepth 1 -name 'hbase-*.jar' ! -name '*-tests.jar' ! -name 'hbase-it-*' \
               ! -name 'hbase-protocol-shaded-*' ! -name 'hbase-shaded-*' ! -name 'hbase-resource-bundle-*' \
               ! -name 'hbase-annotations-*' ! -name 'hbase-testing-util-*' | sort > "$O/$S-jars.txt" ;;
  cassandra) find "$B"/lib -maxdepth 1 -name 'apache-cassandra-[0-9]*.jar' | sort > "$O/$S-jars.txt" ;;
  *) echo "unknown system $S" >&2; exit 2 ;;
esac
find "$B" -name '*.jar' | sort | comm -23 - "$O/$S-jars.txt" > "$O/$S-aux.txt"
echo "$S: $(wc -l < "$O/$S-jars.txt") main jars, $(wc -l < "$O/$S-aux.txt") aux jars"
"$SB/bin/spotbugs" -textui -maxHeap 24000 -effort:default -xml:withMessages -output "$O/$S-spotbugs.xml" \
  -auxclasspathFromFile "$O/$S-aux.txt" -analyzeFromFile "$O/$S-jars.txt" > "$O/$S-spotbugs.log" 2>&1
echo "$S: exit $? ; $(grep -c '<BugInstance' "$O/$S-spotbugs.xml") bug instances"
