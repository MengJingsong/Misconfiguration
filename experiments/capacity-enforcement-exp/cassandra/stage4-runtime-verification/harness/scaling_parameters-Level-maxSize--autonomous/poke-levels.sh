#!/bin/bash
# Observation trigger (deviation, recorded): when run <ID>'s major compaction has returned, call
# `nodetool enableautocompaction keyspace1 standard1` (ColumnFamilyStore.java:3013-3016 -> submitBackground -> formLevels -> Level TRACE).
# Changes no data and no option (autocompaction is already enabled). Gives up after 40 min.
ID=$1; R=/mydata/jingsong-cass-s4/o238
for i in $(seq 1 480); do grep -q '^COMPACT exit' $R/cluster/$ID-driver.log 2>/dev/null && break; sleep 5; done
grep -q '^COMPACT exit' $R/cluster/$ID-driver.log || exit 1
sleep 2
echo "POKE $(date +%s%3N) $(date -u +%FT%T)" > $R/cluster/$ID/readings/poke.txt
$R/node-src/bin/nodetool enableautocompaction keyspace1 standard1 >> $R/cluster/$ID/readings/poke.txt 2>&1
echo "rc=$? $(date -u +%FT%T)" >> $R/cluster/$ID/readings/poke.txt
