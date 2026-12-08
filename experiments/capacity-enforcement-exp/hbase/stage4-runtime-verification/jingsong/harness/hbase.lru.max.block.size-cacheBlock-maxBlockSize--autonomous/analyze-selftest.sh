#!/usr/bin/env bash
# Known-answer check of analyze.py before the freeze (lesson of order 15): fake inputs in the real formats.
# Case P (all bands met) must print VERDICT ... Confirmed; case F (a rejecting arm caches one block, a cluster
# run C that caches t_big) must print the failing band names.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
T=${1:?workdir}; rm -rf "$T"; mkdir -p "$T"
MiB=1048576
mkunit() { # dir variant
  local d=$1; mkdir -p "$d"
  local h=4194488 e=4194632 hs=65720 es=65864
  {
  for a in default eq 8MiB; do
    k=unset; [ $a = eq ] && k=$h; [ $a = 8MiB ] && k=8388608
    echo "O24 $a knob=$k nBig=50 h=$h eBig=$e predSizeIfAll=$((50*e)) dSizeBig=$((50*e)) blocksBig=50 dataBlocksBig=50 failed=0 hitsBig=50 dHeapB=$((50*e+70000)) dHeapMiB=200.07 allocBigB=420000000 hSmall=$hs eSmall=$es dSizeSmall=$((40*es)) blocksSmall=40 dataBlocksSmall=40 failedAfterSmall=0 hitsSmall=40 s0=1 maxSize=536870912 acceptable=531502203"
  done
  for a in eqMinus1 1MiB; do
    k=$((h-1)); [ $a = 1MiB ] && k=1048576
    nb=0; ds=0; f=50; [ "$2" = F ] && [ $a = 1MiB ] && { nb=1; ds=$e; f=49; }
    echo "O24 $a knob=$k nBig=50 h=$h eBig=$e predSizeIfAll=$((50*e)) dSizeBig=$ds blocksBig=$nb dataBlocksBig=$nb failed=$f hitsBig=$nb dHeapB=12000 dHeapMiB=0.01 allocBigB=210000000 hSmall=$hs eSmall=$es dSizeSmall=$((40*es)) blocksSmall=40 dataBlocksSmall=40 failedAfterSmall=0 hitsSmall=40 s0=1 maxSize=536870912 acceptable=531502203"
  done
  } > "$d/unit-O24.txt"
  printf '2026-12-08T10:00:00,000 WARN  [Time-limited test] hfile.LruAdaptiveBlockCache(510): Trying to cache too large a block big @ 205520896 is %s which is larger than %s\n' $h $((h-1)) $h 1048576 > "$d/unit-warn.txt"
  echo "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 20.1 s - in org.apache.hadoop.hbase.io.hfile.TestLruAdaptiveMaxBlockSizeCap" > "$d/unit-counts.txt"
}
mkhist() { # file total bytes_B
  printf '\n num     #instances         #bytes  class name\n----------------------------------------------\n   1:          5200       %s  [B\n   2:        100000        4000000  java.lang.String\nTotal        385720       %s\n' "$2" "$1" > "$3"
}
mkcluster() { # dir variant
  local d=$1
  for X in A B C; do
    o=$d/run$X; mkdir -p "$o"
    knob='(absent)'; [ $X = B ] && knob=8388608; [ $X = C ] && knob=1048576
    printf '"main.LruAdaptiveBlockCache.EvictionThread" #20 daemon prio=5 os_prio=0 tid=0x1 nid=0x2 in Object.wait()\n\tat org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache$EvictionThread.run(LruAdaptiveBlockCache.java:1030)\n' > "$o/threads.txt"
    printf 'CONF hfile.block.cache.policy = AdaptiveLRU | source hbase-site.xml\nCONF hfile.block.cache.size = 0.4 | source hbase-site.xml\nCONF hbase.lru.max.block.size = %s | source %s\n' "$knob" hbase-site.xml > "$o/conf-effective.txt"
    echo "10000 row(s)" > "$o/count-small.txt"; echo "4000 row(s)" > "$o/count-big1.txt"; echo "4000 row(s)" > "$o/count-big2.txt"
    base=609216; free=829758144
    s1=$((base+103*MiB)); d1=1429
    if [ $X = C ] && [ "$2" = P ]; then s2=$((s1+20000)); d2=$((d1+1)); f2=99; w=1; b2=$((50*MiB+3*MiB));
    elif [ $X = C ]; then s2=$((s1+391*MiB)); d2=$((d1+98)); f2=0; w=0; b2=$((50*MiB+391*MiB));
    else s2=$((s1+391*MiB)); d2=$((d1+98)); f2=0; w=0; b2=$((50*MiB+391*MiB)); fi
    f3=$f2; [ $X = C ] && f3=$((f2*2))
    for i in 0 1 2 3; do
      case $i in 0) s=$base; dd=0; f=0;; 1) s=$s1; dd=$d1; f=0;; 2) s=$s2; dd=$d2; f=$f2;; 3) s=$s2; dd=$d2; f=$f3;; esac
      echo "{\"regionCount\": 4, \"blockCacheSize\": $s, \"blockCacheCount\": $dd, \"blockCacheDataBlockCount\": $dd, \"blockCacheFailedInsertionCount\": $f, \"blockCacheFreeSize\": $((free+base-s)), \"blockCacheMissCount\": 0, \"blockCacheHitCount\": 0, \"blockCacheEvictionCount\": 0, \"memStoreSize\": 0}" > "$o/M$i.json"
    done
    mkhist 40000000 11000000 "$o/M0-hist.txt"; mkhist 150000000 $((50*MiB)) "$o/M1-hist.txt"
    mkhist 560000000 $b2 "$o/M2-hist.txt"; mkhist 560000000 $b2 "$o/M3-hist.txt"
    : > "$o/warn-lines.txt"; for n in $(seq 1 $w); do echo "WARN Trying to cache too large a block x @ 0 is 4200000 which is larger than 1048576" >> "$o/warn-lines.txt"; done
  done
}
for v in P F; do
  mkunit "$T/unit-$v" $v; mkcluster "$T/cluster-$v" $v
  echo "===== variant $v unit"; python3 -I "$HERE/analyze.py" unit "$T/unit-$v" | grep -E 'FAIL|VERDICT'
  echo "===== variant $v cluster"; python3 -I "$HERE/analyze.py" cluster "$T/cluster-$v" | grep -E 'FAIL|VERDICT'
done
