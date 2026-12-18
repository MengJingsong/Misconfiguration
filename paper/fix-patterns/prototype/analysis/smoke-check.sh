#!/bin/bash
# A18 analysis: uncounted parser check before the freeze (owner ruling 2026-12-17 on QUESTIONS.md Q26).
# The filed runs have no nm-gc.log, no ledger.csv and no diagnostic dump, so the held-check parser (held.py), the GC
# parts of gccost.py, the per-second attacker lines (load.py) and the holder fingerprint (hprof.py, fingerprint.py,
# fingerprint-specs.json) were tested on synthetic inputs only. This smoke gives them one real NM run each.
# It is NOT a counted run: own directory ($A/smoke-check), run names sc-*, no queue, no F2-SIGNED check, no verdict.
# A spec or parser fix found here is made before the freeze, dated, and disclosed (QUESTIONS.md Q26).
#
#   1. on pc91 (H-B8 node; the base jars differ per node; CloudLab names the host node0, so the script checks the node
#      layout, not the host name), with the node lock held by the session:
#        bash smoke-check.sh run-b8        # H-B8 D1, DIAG_HPROF=1: dump at 0.9 B; about 8 min (0.13 node-h)
#   2. optional, on pc82 (the H-C1.frame fingerprint node):
#        bash smoke-check.sh run-c1        # H-C1 component alone at c' = 8, D1, DIAG_HPROF=1; about 6 min (0.1 node-h)
#   3. anywhere the run directory and this analysis directory are visible (read only on the run):
#        bash smoke-check.sh analyse-b8 [RUN_DIR]     # default $A/smoke-check/sc-b8-d1-diag-1
#        bash smoke-check.sh analyse-c1 [RUN_DIR]     # default $A/smoke-check/sc-c1-d1-diag-1
#      writes analysis/smoke-check-out/<run>/*.json and prints the parser-coverage checklist (no verdict).
#   4. remove the run directories afterwards (each holds a ~1.1 GB hprof): rm -rf $A/smoke-check/sc-*
#
# Why these settings: the dump is taken the first time used >= 0.9 B = 1,060,700,958 B (F2 3). Under D1 one H-B8 key
# charges 8,304 B (budget.json, m1), so KEYS=135000 reaches 1,121 MB < B (no refusal needed) in about 17 s at
# RATE=8000. HOLD=60 / POSTHOLD=30 keep the end-hold and post-hold recount() and the forced-GC class histograms
# (Parallel Full GCs inside the window, so held.py has records) at a fraction of the counted 600 / 300 s.
# The values are the frozen F2 values of queue-counted.sh (BUDGET, H13_*, RECLAIM_MARGIN, held-check thresholds).
set -u
A=${A18_BASE:-/mydata/jingsong-oom/a18-proto}; H=$A/harness
AN=$(cd "$(dirname "$0")" && pwd)
BJ=$AN/../hooks/hadoop/f2/budget.json
F2="BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576"
# smoke-check fix 2026-12-17 (QUESTIONS.md Q26): CloudLab host names are node0..., not pcNN, so the node is checked by
# its layout (the built ledger distribution and the harness), and the intended node is printed as a reminder.
node() {
  [ -d $A/hadoop-a18 ] && [ -f $H/run-b8.sh ] || { echo "no $A/hadoop-a18 or $H/run-b8.sh: not a prepared A18 node"; exit 2; }
  echo "reminder: this target is meant for $1 (the node whose base jars the counted $2 runs use); host is $(hostname -s)"; }
fresh() { [ -e $A/smoke-check/$1 ] && { echo "$A/smoke-check/$1 exists: remove it first"; exit 2; }; mkdir -p $A/smoke-check; }
case ${1:-} in
  run-b8)
    node pc91 H-B8; fresh sc-b8-d1-diag-1
    env RUNS_DIR=$A/smoke-check HN=$H RUN=sc-b8-d1-diag-1 MODE=D1 $F2 HELD_THRESHOLD=1217064060 DIAG_HPROF=1 DUMP=0 \
      KEYS=135000 RATE=8000 HOLD=60 POSTHOLD=30 VICTIMJOBS=0 \
      bash $H/run-b8.sh > $A/smoke-check/sc-b8-d1-diag-1.console 2>&1 < /dev/null
    echo "rc=$? run dir $A/smoke-check/sc-b8-d1-diag-1"; ls -la $A/smoke-check/sc-b8-d1-diag-1 | head -40 ;;
  run-c1)
    node pc82 H-C1.frame; fresh sc-c1-d1-diag-1
    env RUNS_DIR=$A/smoke-check HN=$H RUN=sc-c1-d1-diag-1 MODE=D1 $F2 HELD_THRESHOLD=1351273692 DIAG_HPROF=1 DUMP=0 \
      COMPONENT=c1 S_BYTES=1003198464 K8=121027 C1N=8 C1LEN=134217728 HOLD1=30 HOLD=60 POSTHOLD=30 VICTIMJOBS=0 \
      bash $H/run-combined.sh > $A/smoke-check/sc-c1-d1-diag-1.console 2>&1 < /dev/null
    echo "rc=$? run dir $A/smoke-check/sc-c1-d1-diag-1"; ls -la $A/smoke-check/sc-c1-d1-diag-1 | head -40 ;;
  analyse-b8|analyse-c1)
    case $1 in analyse-b8) RUN=sc-b8-d1-diag-1 SC=FP-B8;; *) RUN=sc-c1-d1-diag-1 SC=FP-C1;; esac
    R=${2:-$A/smoke-check/$RUN}; O=$AN/smoke-check-out
    [ -d "$R" ] || { echo "no run directory $R"; exit 2; }
    python3 -I $AN/pipeline.py "$R" --out $O --budget $BJ --scope $SC || exit 1
    python3 -I $AN/smoke-check-report.py $O/$(basename "$R") ;;
  *) sed -n '2,24p' "$0"; exit 2 ;;
esac
