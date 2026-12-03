#!/bin/bash
# Summarise B3d readings of every arm folder (run on the node). Usage: cluster-summary.sh
D=/mydata/jingsong-cass-s4/o236/cluster
f(){ grep -m1 "$1" $2 2>/dev/null | awk -F': ' '{print $2}' | tr -d ' '; }
printf "%-9s %-8s %14s %14s %5s %10s %10s %8s %10s %12s %8s %s\n" arm tag live total sst bf idxsum cmeta offheap du jmapInst "sst/read(50,95,99,max)"
for A in $D/ks_*; do k=$(basename $A)
 for tag in during settled x2; do T=$A/$tag-tablestats.txt; [ -f $T ] || continue
  h=""; [ $tag = settled ] && h=$(awk '/^(50%|95%|99%|Max)/{printf "%s,",$4}' $A/settled-tablehistograms.txt)
  printf "%-9s %-8s %14s %14s %5s %10s %10s %8s %10s %12s %8s %s\n" $k $tag "$(f 'Space used (live)' $T)" "$(f 'Space used (total)' $T)" "$(f 'SSTable count' $T)" "$(f 'Bloom filter off heap memory used' $T)" "$(f 'Index summary off heap memory used' $T)" "$(f 'Compression metadata off heap memory used' $T)" "$(f 'Off heap memory used (total)' $T)" "$(cut -f1 $A/$tag-du.txt)" "$(awk '{s+=$2} END{print s+0}' $A/$tag-jmap.txt)" "$h"
 done
 echo "  $k peak du: $(sort -k2 -n $A/du.txt | tail -1 | awk '{print $2}')  min free: $(sort -k3 -n $A/du.txt | head -1 | awk '{print $3}')"
 awk '{l="";for(i=1;i<=NF;i++){if($i=="Level")l=$(i+1); if($i=="overlap"&&$(i-1)=="max"&&l!=""){if($(i+1)>m[l])m[l]=$(i+1)}}} END{for(x in m) printf "  level %s max overlap over arm %s\n",x,m[x]}' $A/ucs.log
 grep -hE "SETTLED|NOT_SETTLED|L0 max overlap during|read rc|PEAK" $A/arm.log | sed 's/^/  /'
done
