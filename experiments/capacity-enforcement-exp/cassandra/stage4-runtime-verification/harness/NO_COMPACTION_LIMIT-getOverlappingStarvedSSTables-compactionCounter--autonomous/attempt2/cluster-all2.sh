#!/bin/bash
# Attempt-2 driver: arms 25, 5, 50, 1000000 (B3e order), then the N=25 repeat (AM6) if < 3 h elapsed; restores line 69 to 25; wipes bulk data.
O=/mydata/jingsong-cass-s4/o235-c2; W=$O/cassandra; C=$O/cluster; t0=$(date +%s)
for a in 25:25 5:5 50:50 1000000:1000000 25:25b; do
  N=${a%%:*}; T=${a##*:}
  if [ $T = 25b ] && [ $(( $(date +%s)-t0 )) -gt 10800 ]; then echo "SKIP repeat (elapsed)"; continue; fi
  bash $O/harness/cluster-arm2.sh $N $T
  rm -rf $C/data $C/commitlog $C/hints $C/saved_caches $C/cdc
done
cd $W && sed -i -E 's/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = 25;/' src/java/org/apache/cassandra/db/compaction/LeveledManifest.java && grep -n "NO_COMPACTION_LIMIT =" src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
echo "ALL-DONE $(date)"
