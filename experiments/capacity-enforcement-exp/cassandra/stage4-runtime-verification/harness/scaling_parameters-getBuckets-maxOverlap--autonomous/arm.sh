#!/bin/bash
# B3e for one arm (amended AM5). Usage: arm.sh KS T FP NB POPMODE SIZE [LAG] [X2]
set -u
. /mydata/jingsong-cass-s4/o236/harness/lib.sh
KS=$1 T=$2 FP=$3 NB=$4 PM=$5 SZ=$6 LAG=${7:-0} X2=${8:-0}
A=$W/cluster/$KS; mkdir -p $A
exec > >(tee -a $A/arm.log) 2>&1
log "ARM $KS T=$T fp=$FP batches=$NB pop=$PM size=$SZ lag=$LAG x2=$X2"
df -B1 /mydata | tail -1; free=$(df -B1 --output=avail /mydata | tail -1); [ $free -lt 12000000000 ] && { log "DISK LOW $free"; exit 2; }
timeout 120 $C/bin/cqlsh 127.0.0.1 -e "CREATE KEYSPACE $KS WITH replication = {'class':'SimpleStrategy','replication_factor':1}; CREATE TABLE $KS.standard1 (key blob PRIMARY KEY, \"C0\" blob, \"C1\" blob, \"C2\" blob, \"C3\" blob, \"C4\" blob) WITH compaction = {'class':'UnifiedCompactionStrategy','scaling_parameters':'$T'} AND compression = {'enabled':'false'} AND bloom_filter_fp_chance = $FP;"
timeout 120 $C/bin/cqlsh 127.0.0.1 -e "DESCRIBE TABLE $KS.standard1" | tee $A/describe.txt | grep -E "compaction|bloom|compression"
( while sleep 2; do echo "$(date +%s) $(du -sb $N/data/$KS 2>/dev/null | cut -f1) $(df -B1 --output=avail /mydata | tail -1)"; done ) > $A/du.txt &
SAMP=$!
tail -n0 -F $N/logs/debug.log 2>/dev/null | grep --line-buffered -E 'max overlap|Selected compaction' > $A/ucs.log &
TAILP=$!
log "sampler $SAMP tail $TAILP"
[ $LAG = 1 ] && { $NT setcompactionthroughput 1; $NT getcompactionthroughput; }
for i in $(seq 0 $((NB-1))); do write_batch $KS $i $PM $SZ; done
log "LOAD DONE"
if [ $LAG = 1 ]; then
  measure $KS during
  awk '/^.*Level 0 .*max overlap/{for(i=1;i<=NF;i++) if($i=="overlap") print $(i+1)}' $A/ucs.log | sort -n | tail -1 | sed 's/^/L0 max overlap during load: /'
  $NT setcompactionthroughput 0; $NT getcompactionthroughput
fi
settle $KS; echo "settle rc $?"
measure $KS settled
if [ $PM = ow ]; then R="UNIFORM(1..65536)"; else R="UNIFORM(1..$((NB*65536)))"; fi
$C/tools/bin/cassandra-stress read n=200000 no-warmup cl=ONE -pop "dist=$R" -col "n=FIXED(5)" "size=FIXED($SZ)" -schema keyspace=$KS -rate threads=32 -node 127.0.0.1 > $A/stress-read.txt 2>&1
echo "read rc $? $(grep -E 'Total partitions|Total errors|Op rate' $A/stress-read.txt | tr -s ' ' | tr '\n' ';')"
$NT tablehistograms $KS standard1 | tee $A/settled-tablehistograms.txt
if [ $X2 = 1 ]; then
  log "X2 extension batches $NB..$((2*NB-1))"
  for i in $(seq $NB $((2*NB-1))); do write_batch $KS $i $PM $SZ; done
  log "X2 LOAD DONE"; settle $KS; echo "settle rc $?"; measure $KS x2
fi
kill $SAMP $TAILP; pkill -P $$ tail 2>/dev/null
sort -k2 -n $A/du.txt | tail -1 | sed 's/^/PEAK du: /'
awk '{for(i=1;i<=NF;i++) if($i=="Level"){l=$(i+1)} ; for(i=1;i<=NF;i++) if($i=="overlap" && $(i-1)=="max"){ if($(i+1)>m[l]) m[l]=$(i+1)}} END{for(k in m) print "level",k,"max overlap over arm",m[k]}' $A/ucs.log
timeout 120 $C/bin/cqlsh 127.0.0.1 -e "DROP KEYSPACE $KS;"
sleep 5; ls $N/data | grep "^$KS" ; du -sb $N/data/$KS* 2>/dev/null
log "ARM DONE $KS"
