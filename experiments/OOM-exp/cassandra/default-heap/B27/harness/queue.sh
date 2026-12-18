#!/usr/bin/env bash
# A11 B27 at the shipped default (frozen order DT-1, DC-1, DT-2, DT-3): one detached driver on the victim pc75.
# usage (on pc75): setsid -f bash harness/queue.sh > logs/queue.out 2>&1
# A lifetime that fails before load start (start-up, flags) is rerun once (DESIGN §4.5), suffix -b.
cd /mydata/jingsong-oom/a11-B27
export B27_VICTIM=pc75   # DESIGN §0: pc72 rebooted under LAN ingress; victim pc75, clients pc82
DT='--place pc82=54250 --per-jvm 2000 --seconds 600 --hist-step 30'
DC='--place pc82=15500 --per-jvm 2000 --seconds 600 --hist-step 30'
echo "queue start $(date +%FT%T%z)" >> logs/queue.log
for spec in "DT-1 DT $DT" "DC-1 DC $DC" "DT-2 DT $DT" "DT-3 DT $DT"; do
  set -- $spec; id=$1; arm=$2; shift 2
  if [ -e logs/STOP-QUEUE ]; then echo "STOP-QUEUE present, not starting $id" >> logs/queue.log; break; fi
  python3 harness/b27d-run.py run $id $arm "$@" > logs/$id.driver.txt 2>&1; rc=$?
  if grep -q '^\S* \S* FAIL\|FAIL: ' logs/$id/summary.txt && ! grep -q 't0 = ' logs/$id/summary.txt; then
    echo "$id failed before load (rc=$rc), rerun once as $id-b $(date +%T)" >> logs/queue.log
    python3 harness/b27d-run.py run $id-b $arm "$@" > logs/$id-b.driver.txt 2>&1; rc=$?; id=$id-b
  fi
  echo "$id rc=$rc $(date +%FT%T%z) $(python3 -c "import json;c=json.load(open('logs/$id/class.json'));print(c['outcome'],c['t_endpoint_s'],c['max60_excl'],c['invalid'])" 2>&1)" >> logs/queue.log
  sleep 60   # TIME-WAIT on the clients (60 s), then the driver's own check
done
echo "queue done $(date +%FT%T%z)" >> logs/queue.log
