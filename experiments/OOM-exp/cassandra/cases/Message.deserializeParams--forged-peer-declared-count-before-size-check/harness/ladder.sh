#!/usr/bin/env bash
# U19 phase E (design §2.5 phase E, as frozen): T-heap ladder with FHEAP (n = 2^28), dumps off, JFR on:
# 2,560 -> 3,072 -> 3,328 -> 3,584 -> 4,096 MiB, stopping at the first survivor; one 16-MiB-multiple bisection step between
# the largest failing and the first surviving heap; then 2 more runs at the largest failing heap (>= 3 there in all, the
# 2,048 phase-C runs count if 2,048 is the largest failing); then T-heap-def x1 at 31,744 (FMAX, JFR on).
W=/mydata/s4/u19; H=$W/harness
echo $$ > /mydata/s4/DRIVER-u19.pid
exec >> $W/runs/queue.log 2>&1
one(){ local rid=$1 h=$2 k=${3:-FHEAP}; [ -e $W/QUEUE-STOP ] && exit 0
  if [ ! -e $W/runs/$rid/result.txt ]; then
    echo "$(date +%s) $(TZ=America/New_York date +%T) start $rid"
    bash $H/run.sh $rid base $h $k 1 0; bash $H/post.sh $W/runs/$rid
    echo "$(date +%s) $(TZ=America/New_York date +%T) end $rid: $(grep class= $W/runs/$rid/result.txt | tail -1)"; fi
  grep -q "class=OOM-heap" $W/runs/$rid/result.txt; }
lo=2048; hi=
for h in 2560 3072 3328 3584 4096; do
  if one THL_$h $h; then lo=$h; else hi=$h; break; fi
done
echo "LADDER: largest failing=$lo first surviving=${hi:-none}"
if [ -n "$hi" ] && [ $(( hi - lo )) -gt 16 ]; then
  mid=$(( (lo + hi) / 2 / 16 * 16 ))
  if one THL_$mid $mid; then lo=$mid; else hi=$mid; fi
  echo "LADDER: after bisection largest failing=$lo smallest surviving=$hi"
fi
if [ "$lo" != 2048 ]; then one THL_${lo}_r2 $lo; one THL_${lo}_r3 $lo; fi
one THEAPDEF_r1 31744 FMAX
echo "$(date +%s) $(TZ=America/New_York date +%T) LADDER-DONE lo=$lo hi=$hi"
rm -f /mydata/s4/DRIVER-u19.pid
