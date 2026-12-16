#!/bin/bash
# A18 Hadoop F2 queue, phase 1, pc91 (H-B8's original node): OFF idle warm-ups (H-B8 state) x3, OFF attack check H-B8
# x1 (R-m8), STOCK matched control H-B8 CA (one key, 400,000 requests, original window) x3. Logs: $A18_BASE/f2/<run>/.
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/f2 HN=$H
cd $A; mkdir -p f2
q() { echo "$(date +%s) $(date +%T) START $*" >> f2/queue-pc91.log; env "$@" >> f2/queue-pc91.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> f2/queue-pc91.log; }
for i in 1 2 3; do q RUN=f2-wu-b8-$i MODE=OFF STATE=b8 bash $H/f2-warmup.sh; done
q RUN=f2-b8-off-attack-1 MODE=OFF DUMP=0 KEYS=400000 RATE=8000 bash $H/run-b8.sh
for i in 1 2 3; do q RUN=f2-b8-ca-stock-$i MODE=STOCK DUMP=0 B8MODE=same KEYS=400000 RATE=8000 bash $H/run-b8.sh; done
touch f2/queue1-pc91.done
