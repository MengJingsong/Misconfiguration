#!/usr/bin/env bash
# U18 phase E under amendment A1 (2026-12-08): T-heap (L = 2,040,109,465) ladder run DOWNWARD because T-heap survived
# at 2,048 MiB (O3). Start at 1,792 MiB (112 regions < 122), then bisect in 16-MiB steps between the largest failing
# heap (lo) and the smallest surviving heap (hi, 2,048), then 2 more runs at the largest failing heap, then
# T-heap-def x1 at 31,744. Dumps off, JFR on. Same run.sh / post.sh as every arm.
W=/mydata/s4/u18; H=$W/harness
echo $$ > /mydata/s4/DRIVER-u18.pid
exec >> $W/runs/queue.log 2>&1
one(){ local rid=$1 h=$2; [ -e $W/QUEUE-STOP ] && exit 0
  if [ ! -e $W/runs/$rid/result.txt ]; then
    echo "$(date +%s) $(TZ=America/New_York date +%T) start $rid"
    bash $H/run.sh $rid base $h HEAP 1 0; bash $H/post.sh $W/runs/$rid
    echo "$(date +%s) $(TZ=America/New_York date +%T) end $rid: $(grep class= $W/runs/$rid/result.txt | tail -1)"; fi
  grep -q "class=OOM-heap" $W/runs/$rid/result.txt; }
lo=; hi=2048
if one THL_1792 1792; then lo=1792; else echo "LADDER: 1792 survived; stop"; fi
while [ -n "$lo" ] && [ $(( hi - lo )) -gt 16 ]; do
  mid=$(( (lo + hi) / 2 / 16 * 16 ))
  if one THL_$mid $mid; then lo=$mid; else hi=$mid; fi
done
echo "LADDER: largest failing=$lo smallest surviving=$hi"
if [ -n "$lo" ]; then one THL_${lo}_r2 $lo; one THL_${lo}_r3 $lo; fi
one THEAPDEF_r1 31744
echo "$(date +%s) LADDER-DONE lo=$lo hi=$hi"
rm -f /mydata/s4/DRIVER-u18.pid
