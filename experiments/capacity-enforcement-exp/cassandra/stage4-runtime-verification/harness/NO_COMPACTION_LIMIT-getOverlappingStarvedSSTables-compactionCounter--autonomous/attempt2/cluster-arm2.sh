#!/bin/bash
# B3e of case 235, cluster attempt 2 (amended 2026-12-02 AM1-AM7; owner ruling 2026-12-03 AM8: >= 10 passes, drain criterion, cap 14).
# Usage: cluster-arm2.sh N TAG
set -u
N=$1; TAG=$2
O=/mydata/jingsong-cass-s4/o235-c2; W=$O/cassandra; C=$O/cluster; A=$C/arm-$TAG; H=$O/harness
LM=src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
PMIN=10; PMAX=14; K=3; DRAINED=3
mkdir -p $A; cd $W
exec > >(tee -a $A/arm.log) 2>&1
ms(){ date +%s%3N; }
stats(){ echo "== $1 $(ms)"; timeout 60 bin/nodetool tablestats keyspace1.standard1 | grep -E "Space used|SSTable count|SSTables in each level|SSTable bytes in each level"; du -sb $C/data/keyspace1; }
l3(){ timeout 60 bin/nodetool tablestats keyspace1.standard1 2>/dev/null | awk -F'[][]' '/SSTables in each level/{split($2,a,", *"); print a[4]+0; exit}'; }
stress(){ tools/bin/cassandra-stress write n=200000 no-warmup -pop seq=1..200000 -col n=FIXED\(1\) size=FIXED\(1000\) -rate threads=8 throttle=5000/s -node 127.0.0.1 > $A/stress-$1.log 2>&1; echo "stress $1 exit $?"; grep -E "^Total partitions|^Total errors|^Op rate|^Total operation time" $A/stress-$1.log; }
echo "ARM-START N=$N TAG=$TAG $(ms)"
set -x
sed -i -E "s/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = $N;/" $LM
grep -n "NO_COMPACTION_LIMIT =" $LM
ant jar </dev/null > $A/ant-jar.log 2>&1; echo "ant jar exit $?"; tail -2 $A/ant-jar.log
javap -constants -p -cp build/classes/main org.apache.cassandra.db.compaction.LeveledManifest | grep NO_COMPACTION_LIMIT
rm -rf $C/data $C/commitlog $C/hints $C/saved_caches $C/cdc logs/*
ulimit -n 100000
systemd-run --user --scope -p MemorySwapMax=0 bin/cassandra -p $C/cassandra.pid > $A/start.out 2>&1
for i in $(seq 1 60); do
  sleep 5
  pid=$(cat $C/cassandra.pid 2>/dev/null)
  [ -n "$pid" ] && ! kill -0 $pid 2>/dev/null && { echo "DAEMON DIED"; exit 1; }
  ss -ltn 2>/dev/null | grep -q ':9042 ' && timeout 30 bin/nodetool status 2>/dev/null | grep -q "^UN" && break
done
timeout 30 bin/nodetool status | grep "^UN" || { echo "NODE NOT UP"; exit 1; }
setsid nohup bash $H/sampler.sh > $A/disk.csv 2>&1 < /dev/null & echo $! > $A/sampler.pid
bin/cqlsh 127.0.0.1 -e "CREATE KEYSPACE keyspace1 WITH replication = {'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE keyspace1.standard1 (key blob PRIMARY KEY, \"C0\" blob, \"C1\" blob, \"C2\" blob, \"C3\" blob, \"C4\" blob) WITH compression = {'enabled':'false'} AND compaction = {'class':'LeveledCompactionStrategy','sstable_size_in_mb':'1','fanout_size':'10','single_sstable_uplevel':'false'};"
echo "PHASE1 start $(ms)"
stress p1
timeout 300 bin/nodetool flush keyspace1 standard1
bash $H/quiesce.sh
stats P1
SL=$(wc -l < logs/system.log); DL=$(wc -l < logs/debug.log); echo "ALTER at system.log line $SL debug.log line $DL $(ms)"
bin/cqlsh 127.0.0.1 -e "ALTER TABLE keyspace1.standard1 WITH compaction = {'class':'LeveledCompactionStrategy','sstable_size_in_mb':'4','fanout_size':'10','single_sstable_uplevel':'false'};"
timeout 60 bin/nodetool setlogginglevel org.apache.cassandra.db.compaction.LeveledManifest TRACE
echo "PHASE2 start $(ms)"
set +x
declare -a R3 Q3
STOP=cap
for p in $(seq 1 $PMAX); do
  stress p2-$p
  w=$(bash $H/drainwait.sh | tail -1); x=$(l3)
  R3[$p]=$x; Q3[$p]=${w%% *}
  echo "PASS $p L3=$x wait=$w rounds=$(sed -n "$((SL+1)),\$p" logs/system.log | grep -c 'to level=2') T=$(sed -n "$((SL+1)),\$p" logs/system.log | grep -c 'Adding high-level (L3)') $(ms)"
  if [ $p -ge $PMIN ] && [ "${Q3[$p]}" = quiet ]; then
    if [ "$x" -le $DRAINED ]; then STOP=drained; break; fi
    same=1; for j in $(seq $((p-K)) $p); do [ "${Q3[$j]}" = quiet ] && [ "${R3[$j]}" = "$x" ] || same=0; done
    [ $same = 1 ] && { STOP=stalled; break; }
  fi
done
echo "DRAIN-STOP $STOP after pass $p L3=${R3[$p]} $(ms)"
set -x
timeout 300 bin/nodetool flush keyspace1 standard1
bash $H/quiesce.sh
stats Q
echo "PHASE2-END system.log lines $(wc -l < logs/system.log) $(ms)"
timeout 1800 bin/nodetool compact keyspace1 standard1; echo "compact exit $?"
bash $H/quiesce.sh
stats F
timeout 60 bin/nodetool info | grep -i heap
kill $(cat $A/sampler.pid)
kill $(cat $C/cassandra.pid)
for i in $(seq 1 30); do kill -0 $(cat $C/cassandra.pid) 2>/dev/null || break; sleep 2; done
kill -0 $(cat $C/cassandra.pid) 2>/dev/null && kill -9 $(cat $C/cassandra.pid)
sleep 2
ps -eo pid,cmd | grep -E "[C]assandraDaemon|[S]tress|[s]ampler.sh" || echo "NO-PROCESSES-LEFT"
cp logs/system.log $A/system.log
ls -la logs/ > $A/logs-ls.txt; cp logs/debug.log $A/debug.log; gzip -f $A/debug.log
echo "ARM-DONE $N $TAG $(ms)"
