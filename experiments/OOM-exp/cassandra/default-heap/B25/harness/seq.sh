#!/usr/bin/env bash
# A17 B25: runs the frozen lifetimes one at a time (DESIGN.md §5): DT-1, DC-1, DT-2, DT-3, each `run.py life <label> U <arm> auto 248`.
# No lifetime starts at/after 06:30 America/New_York or when $R/STOP exists. Launch detached:
#   ( setsid nohup bash h/seq.sh < /dev/null > logs/seq.out 2>&1 & )
# After each lifetime: analyze.py line appended to logs/analyze.jsonl. At the end: verdict.py -> logs/verdict.json.
set -u
R=/mydata/jingsong-oom/a17-B25; H=$R/h; L=$R/logs
cd "$R"
log() { echo "[$(TZ=America/New_York date '+%F %T %Z')] $*" | tee -a "$L/seq.log"; }
for spec in "DT-1 T" "DC-1 C" "DT-2 T" "DT-3 T"; do
  set -- $spec; lb=$1; arm=$2
  now=$(TZ=America/New_York date +%H%M)
  if [ -e "$R/STOP" ]; then log "STOP file: $lb not started"; break; fi
  if [ "$now" -ge 0630 ] && [ "$now" -lt 1200 ]; then log "cut-off 06:30 EST passed: $lb not started"; break; fi
  log "start $lb arm $arm"
  python3 -I "$H/run.py" life "$lb" U "$arm" auto 248 > "$L/$lb.driver.out" 2>&1
  log "end $lb rc $? ($(python3 -I -c "import json;d=json.load(open('$L/$lb/summary.json'));print(d.get('endpoint'), 'FAIL=' + str(d.get('FAIL')))" 2>&1))"
  python3 -I "$H/analyze.py" "$lb" >> "$L/analyze.jsonl"
done
python3 -I "$H/verdict.py" "$L/analyze.jsonl" > "$L/verdict.json" 2>&1
log "verdict: $(cat "$L/verdict.json" | head -c 600)"
log "seq done"
