#!/bin/bash
# A18 Hadoop F2 queue, phase 1, pc82: OFF idle warm-ups (H-B13 state) x3; H-B13 per-entry measurement (STOCK, 800k
# mixed-length names, OOM dump, h13-fit -> with_names candidate); STOCK reruns H-B13 T1 (800k x 255-char names) x3
# with the entry count at OOM read from each dump (voiding band); OFF attack check H-B13 x1 (R-m8); STOCK matched
# control H-B13 CA1 (200k files) x3. Logs: $A18_BASE/f2/<run>/.
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/f2 HN=$H
cd $A; mkdir -p f2
[ -d $A/hadoop-stock ] || cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $A/hadoop-stock
q() { echo "$(date +%s) $(date +%T) START $*" >> f2/queue-pc82.log; env "$@" >> f2/queue-pc82.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> f2/queue-pc82.log; }
for i in 1 2 3; do q RUN=f2-wu-b13-$i MODE=OFF STATE=b13 bash $H/f2-warmup.sh; done
q RUN=f2-h13-measure-1 N=800000 LENS=60,120,180,255 KEEPDUMP=0 bash $H/h13-measure.sh
for i in 1 2 3; do
  q RUN=f2-b13-stock-$i MODE=STOCK DUMP=1 N=800000 VICTIM=1 bash $H/run-b13.sh
  R=$A/f2/f2-b13-stock-$i; D=$(ls $R/*.hprof 2>/dev/null | head -1)
  if [ -n "$D" ]; then
    python3 -I $H/h13-fit.py $D --out $R/h13-count.json --perchar 0 >> $R/run.log 2>&1
    rm -f -- "$D"; echo "$(date +%s) dump counted and deleted: $R" >> f2/queue-pc82.log
  fi
done
q RUN=f2-b13-off-attack-1 MODE=OFF DUMP=0 N=800000 VICTIM=1 bash $H/run-b13.sh
for i in 1 2 3; do q RUN=f2-b13-ca1-stock-$i MODE=STOCK DUMP=1 N=200000 VICTIM=1 bash $H/run-b13.sh; done
touch f2/queue1-pc82.done
