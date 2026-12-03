#!/bin/bash
# Summarise o239 cluster readings from $RUN/out (run on the node).
O=/mydata/jingsong-cass-s4/o239/out
for R in R1 R2 R3 R4 R5 R6 R7 R6b; do
  [ -f $O/$R-overlap.log ] || continue
  pk=$(awk '{for(i=1;i<=NF;i++) if($i=="overlap") print $(i+1)}' $O/$R-overlap.log | sort -n | tail -1)
  pk0=$(awk '{for(i=1;i<=NF;i++){ if($i=="Level") l=$(i+1); if($i=="overlap" && l==0) print $(i+1)}}' $O/$R-overlap.log | sort -n | tail -1)
  nl=$(wc -l < $O/$R-overlap.log)
  bgmax=$(awk -F, -v r=$R '$1==r && $4!=""{if($4>m)m=$4; if($5>c)c=$5} END{printf "%d %d", m, c}' $O/bg.csv)
  bmax=$(awk -F, -v r=$R '$1==r && $2 ~ /^batch/{if($5>c)c=$5} END{print c+0}' $O/samples.csv)
  ef=$(awk -F, -v r=$R '$1==r && $2=="endfeed"' $O/samples.csv); st=$(awk -F, -v r=$R '$1==r && $2=="settled"' $O/samples.csv)
  ac=$(awk -F, -v r=$R '$1==r && $2=="aftercompact"' $O/samples.csv)
  err=$(grep -h 'Total errors' $O/$R-stress-*.txt | awk '{print $4}' | sort -u | tr '\n' ' ')
  nb=$(ls $O/$R-stress-*.txt | wc -l)
  echo "$R overlapLines=$nl peakOverlapAny=$pk peakOverlapL0=$pk0 bgPeakBytes/count=$bgmax maxDataDbAtBatch=$bmax batches=$nb errors=[$err] endfeed=[$ef] settled=[$st] aftercompact=[$ac]"
done
