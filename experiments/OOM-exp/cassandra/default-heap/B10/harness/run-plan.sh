#!/bin/bash
# B10-r2 frozen run plan (DESIGN §4): D-T-1, D-C-1, D-T-2, D-T-3, one at a time, each started after the previous run's
# DONE (b10d-run.py returns after stop, dump analysis, analysis and leftovers checks). After each run: excerpt on pc89,
# copied to ~/a11-runs/B10-r2/run/<id>/. Run from the session host under setsid nohup; log run/run-plan.out.
set -u
H=~/a11-runs/B10-r2; B=/mydata/jingsong-oom/a11-B10-r2
cd $H
for spec in "D-T-1 D-T 310" "D-C-1 D-C 124" "D-T-2 D-T 310" "D-T-3 D-T 310"; do
  set -- $spec
  if [ -e $H/run/STOP ]; then echo "$(date '+%F %T') STOP file: not starting $1"; break; fi
  echo "$(date '+%F %T') start $1"
  python3 harness/b10d-run.py run $1 $2 $3 200000 > run/$1.coord.out 2>&1 < /dev/null
  echo "$(date '+%F %T') end $1 rc=$?"
  ssh -o BatchMode=yes pc89 "bash $B/harness/excerpt.sh $1" 2>&1 | tail -1
  mkdir -p run/$1 && ssh -o BatchMode=yes pc89 "cd $B/excerpt-$1 && tar cf - ." | tar xf - -C run/$1/ && cp run/$1.coord.out run/$1/coord.log.copy
  cat run/$1/verdict.txt 2>/dev/null
done
echo "$(date '+%F %T') plan done"
