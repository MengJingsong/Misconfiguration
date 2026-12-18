#!/bin/bash
# V4 2 GiB arms (case.md §2.8), back to back, fresh JHS per run. Usage: arms-2g.sh <list of arm tags>
H=$(dirname $0)
L=""; for s in 1 2 3 4 5 6; do L="$L job_1790000000200_000$s"; done
S=""; for s in $(seq 1 12); do S="$S $(printf job_1790000000210_%04d $s)"; done
CAS=""; for k in 1 2 3 4 5; do CAS="$CAS job_1790000000200_0001 job_1790000000200_0002"; done
for a in "$@"; do
  case $a in
  t2g-*) RUN=$a ARM=T-2G HEAP=2g SEQ="$L" HISTO="1 2" DUMP=1 $H/run.sh ;;
  ca-*)  RUN=$a ARM=CA HEAP=2g SEQ="$CAS" HOLD=600 FINALHISTO=1 $H/run.sh ;;
  cb-*)  RUN=$a ARM=CB HEAP=2g SEQ="$S" HISTO="12" $H/run.sh ;;
  i1-*)  RUN=$a ARM=I1 HEAP=2g SEQ="$L $L" CONF="mapreduce.jobhistory.loadedjobs.cache.size=1" HISTO="12" $H/run.sh ;;
  i2-*)  RUN=$a ARM=I2 HEAP=2g SEQ="$L $L" CONF="mapreduce.jobhistory.loadedtasks.cache.size=52024" HISTO="12" $H/run.sh ;;
  i3-*)  RUN=$a ARM=I3 HEAP=2g SEQ="$L" CONF="mapreduce.jobhistory.loadedjob.tasks.max=52023" HISTO="6" $H/run.sh ;;
  t4g-*) L4=""; for s in 1 2 3 4 5 6; do L4="$L4 job_1790000000400_000$s"; done
         RUN=$a ARM=T-4G HEAP=4g SEQ="$L4" HISTO="1 2" DUMP=1 $H/run.sh ;;
  t8g-*) L8=""; for s in 1 2 3 4 5 6; do L8="$L8 job_1790000000800_000$s"; done
         RUN=$a ARM=T-8G HEAP=8g SEQ="$L8" HISTO="1 2" $H/run.sh ;;
  tdef-*) LD=""; for s in 1 2 3 4 5 6; do LD="$LD job_1790000000900_000$s"; done
         RUN=$a ARM=T-def HEAP=def SEQ="$LD" HISTO="1 2" TMO=1800 $H/run.sh ;;
  esac
  python3 -I $H/summarize.py $(dirname $H)/runs/$a >> $(dirname $H)/runs/summary.txt
done
echo ARMS-DONE "$@"
