#!/bin/bash
# Runs the arms in B3e order; restores line 69 to 25 at the end.
O=/mydata/jingsong-cass-s4/o235; W=$O/cassandra
for N in "$@"; do bash $O/harness/cluster-arm.sh $N; rm -rf $O/cluster/data $O/cluster/commitlog $O/cluster/hints $O/cluster/saved_caches $O/cluster/cdc; done
cd $W && sed -i -E 's/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = 25;/' src/java/org/apache/cassandra/db/compaction/LeveledManifest.java && grep -n "NO_COMPACTION_LIMIT =" src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
echo ALL-DONE
