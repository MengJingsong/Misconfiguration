# Shared functions for arm.sh (B3d/B3e, AM5). Sourced.
W=/mydata/jingsong-cass-s4/o236; C=$W/cassandra; N=$W/node; NT="timeout 120 $C/bin/nodetool"
log(){ echo "[$(date +%s%3N) $(date +%T)] $*"; }
settle(){ # AM5: 6 consecutive quiet polls 10 s apart; 25-min give-up
  local ks=$1 q=0 t0=$(date +%s) out
  while true; do
    out=$(timeout 60 $C/bin/nodetool compactionstats 2>&1)
    if echo "$out" | grep -Eq "pending tasks[: ]+0( |$)" && ! echo "$out" | grep -q "$ks"; then q=$((q+1)); else q=0; fi
    if [ $q -ge 6 ]; then log "SETTLED $ks after $(( $(date +%s)-t0 )) s"; return 0; fi
    if [ $(( $(date +%s)-t0 )) -gt 1500 ]; then log "NOT_SETTLED $ks give-up after 1500 s"; echo "$out" | head -12; return 1; fi
    sleep 10
  done
}
measure(){ # B3d settled readings into $A/<tag>-*
  local ks=$1 tag=$2
  log "MEASURE $ks $tag"
  $NT tablestats $ks.standard1 > $A/$tag-tablestats.txt 2>&1
  grep -E "SSTable count|Space used|off heap memory used|Off heap memory used|SSTables in each level|Number of partitions" $A/$tag-tablestats.txt
  du -sb $N/data/$ks | tee $A/$tag-du.txt
  ls -l $N/data/$ks/standard1-*/*-Data.db > $A/$tag-datafiles.txt 2>&1; awk '{print $5}' $A/$tag-datafiles.txt | sort -n | uniq -c | tee $A/$tag-datasizes.txt
  jmap -histo:live $(cat $N/cassandra.pid) | grep -E 'BigTableReader|BtiTableReader|SSTableReader' > $A/$tag-jmap.txt 2>&1; cat $A/$tag-jmap.txt
  awk '/max overlap/' $A/ucs.log | tail -6 > $A/$tag-lastoverlap.txt; cat $A/$tag-lastoverlap.txt
}
write_batch(){ # ks i popmode size
  local ks=$1 i=$2 pm=$3 sz=$4 pop
  if [ $pm = ow ]; then pop="seq=1..65536"; else pop="seq=$((i*65536+1))..$(((i+1)*65536))"; fi
  $C/tools/bin/cassandra-stress write n=65536 no-warmup cl=ONE -pop $pop -col "n=FIXED(5)" "size=FIXED($sz)" -schema keyspace=$ks -rate threads=32 -node 127.0.0.1 > $A/stress-w.tmp 2>&1
  local rc=$?
  echo "batch $i pop $pop rc $rc $(grep -E 'Total partitions|Total errors|Op rate' $A/stress-w.tmp | tr -s ' ' | tr '\n' ';')"
  [ $rc -ne 0 ] && tail -20 $A/stress-w.tmp
  $NT flush $ks standard1
}
