#!/usr/bin/env bash
# Known-answer check of analyze.py on fabricated inputs (no real reading). Usage: analyze-selftest.sh <workdir>
set -u
W=${1:?workdir}; A=$(dirname "$0")/analyze.py; rm -rf "$W"; mkdir -p "$W"
H=1049000; S=$((7*66500))
mk_unit() { # $1 = file, $2 = aData in K_reject
  {
  for k in 524288 1048576 2097152; do
    echo "O33 part=U1 K=$k blockCount=40 failedInserts=20 currentSize=$((20*k+20*65536)) pred=0 maxEntry=$k entries=40 presentK=20 presentK8=0 presentSmall=20 evictions=0 maxSize=67108864"
  done
  arm() { # name knob aData failed
    local n=$1 kn=$2 ad=$3 f=$4 asum=$(( $3 * H )) cs=$(( $3 * H + S ))
    local g="grp:B/DATA=n7,min66500,max66500,sum$S"; [ "$ad" -gt 0 ] && g="grp:A/DATA=n$ad,min$H,max$H,sum$asum $g"
    local amin=-1 amax=-1; [ "$ad" -gt 0 ] && { amin=$H; amax=$H; }
    echo "O33 part=U2 arm=$n knob=$kn cellsA=40,40 cellsB=400,400 failedAfterA=$f failed=$f sizeAfterA=$asum currentSize=$cs blockCount=$((ad+7)) aData=$ad aSum=$asum aMin=$amin aMax=$amax bBlocks=7 bSum=$S otherBlocks=0 heap0=100000000 heap1=$((100000000+cs+300000)) dHeap=$((cs+300000)) bytesB0=1 bytesB1=1 dBytesB=0 currentSizeAtHeap=$cs allocScans=1 evictions=0 maxSize=268435456 $g"
  }
  arm K_default unset 40 0
  echo "O33-H hMin=$H hMax=$H kReject=$((H-8)) kAdmit=$H"
  arm K_reject $((H-8)) $2 80
  arm K_admit $H 40 0
  arm K_low 524288 0 80
  } > "$1"
}
mk_unit "$W/unit-good.txt" 0; mk_unit "$W/unit-bad.txt" 1
echo "== unit good (expect row 1 Confirmed)"; python3 "$A" unit "$W/unit-good.txt" | grep -E 'FAIL|VERDICT'
echo "== unit bad: K_reject caches 1 file-A block (expect FAIL lines, no Confirmed)"; python3 "$A" unit "$W/unit-bad.txt" | grep -E 'FAIL|VERDICT'
mk_cluster() { # $1 dir, $2 C2 dCount S0S1
  mkdir -p "$1"; echo 4 > "$1/expected-regions.txt"
  for r in C1 C2 C3 C4 C1b; do
    o=$1/run$r; mkdir -p "$o"
    case $r in C1|C1b) ad=1; kn='(absent)';; C3) ad=1; kn=1114112;; C2) ad=0; kn=1048576;; C4) ad=0; kn=524288;; esac
    c1=$(( ad ? 302 : 1 )); [ $r = C2 ] && c1=$2
    s1=$(( ad ? 315000000 : 5000 )); [ $r = C2 ] && [ "$2" -gt 10 ] && s1=315000000
    f2=$(( ad ? 0 : 1198 )); m2=$(( ad ? 300 : 1198 ))
    h2=$(( ad ? 1315000000 : 1001000000 ))
    printf '{"regionCount": 4, "blockCacheSize": 0, "blockCacheCount": 0, "blockCacheFailedInsertionCount": 0, "blockCacheDataMissCount": 0, "blockCacheHitCount": 0, "blockCacheEvictionCount": 0}\n' > "$o/S0.json"
    printf '{"regionCount": 4, "blockCacheSize": %d, "blockCacheCount": %d, "blockCacheFailedInsertionCount": %d, "blockCacheDataMissCount": %d, "blockCacheHitCount": 1, "blockCacheEvictionCount": 0}\n' $s1 $c1 $((f2/2)) $((m2/2)) > "$o/S1.json"
    printf '{"regionCount": 4, "blockCacheSize": %d, "blockCacheCount": %d, "blockCacheFailedInsertionCount": %d, "blockCacheDataMissCount": %d, "blockCacheHitCount": 1, "blockCacheEvictionCount": 0}\n' $s1 $c1 $f2 $m2 > "$o/S2.json"
    printf '{"regionCount": 4, "blockCacheSize": %d, "blockCacheCount": %d, "blockCacheFailedInsertionCount": %d, "blockCacheDataMissCount": %d, "blockCacheHitCount": 1, "blockCacheEvictionCount": 0}\n' $((s1+49600000)) $((c1+751)) $f2 $((m2+750)) > "$o/S3.json"
    for i in 0 1 2 3; do h=1000000000; [ $i -ge 2 ] && h=$h2; echo "Total 1 $h" > "$o/S$i-hist-excerpt.txt"; done
    echo "read_bytes=314572800" > "$o/R1.txt"; echo "read_bytes=314572800" > "$o/R2.txt"; echo "read_bytes=49152000" > "$o/R3.txt"
    printf 'TinyLfuBlockCacheStatsExecutor threads: 1\nLruBlockCache.EvictionThread threads: 0\nLruAdaptiveBlockCache.EvictionThread threads: 0\nBucketCache writer threads: 0\nInitialHeapSize=2147483648 MaxHeapSize=2147483648 UseConcMarkSweepGC\n' > "$o/threads-vmflags.txt"
    printf 'CONF hfile.block.cache.policy = TinyLFU | source hbase-site.xml\nCONF hfile.block.cache.size = 0.4 | source hbase-site.xml\nCONF hbase.tinylfu.max.block.size = %s | source x\nCONF hbase.bucketcache.ioengine = (absent) | source -\n' "$kn" > "$o/conf-effective.txt"
    : > "$o/warn-lines.txt"
  done
}
mk_cluster "$W/cl-good" 1; mk_cluster "$W/cl-bad" 300
echo "== cluster good (expect row 1 Confirmed)"; python3 "$A" cluster "$W/cl-good" | grep -E 'FAIL|VERDICT'
echo "== cluster bad: C2 caches capt (expect FAIL C2 lines)"; python3 "$A" cluster "$W/cl-bad" | grep -E 'FAIL|VERDICT'
