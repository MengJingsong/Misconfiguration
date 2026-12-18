#!/bin/bash
# Dry run of the analysis pipeline on the FILED (non-counted) Hadoop run directories: smoke runs and the F2
# calibration / STOCK evidence. Outcomes do not matter; this shows which inputs the parsers find in the real formats.
# Writes dry-run/results/<run>/*.json, then decide.py -> dry-run/{verdicts.md,checks.md,decide.json}.
# Read-only on hooks/; run from anywhere: bash analysis/dry-run/run-dry.sh
set -eu
A=$(cd "$(dirname "$0")/.." && pwd)
HH=$(cd "$A/../hooks/hadoop" && pwd)
B=$HH/f2/budget.json
O=$A/dry-run/results
rm -rf "$O"; mkdir -p "$O"
P() { python3 -I "$A/pipeline.py" --out "$O" --budget "$B" "$@"; }
# F2 runs: scope from plan-hadoop.json run_scopes where the name matches; the others by explicit scope
P $(ls -d $HH/f2/f2-b13-stock-* $HH/f2/f2a2-comp-b8-stock-* $HH/f2/f2a2-comp-c1-stock-* $HH/f2/f2a2-comb-c1-* \
         $HH/f2/f2-b8-ca-stock-* $HH/f2/f2-b13-ca1-stock-*)
P --scope H-B8  $HH/f2/f2-b8-off-attack-1 $HH/f2/f2-wu-b8-*
P --scope H-B13 $HH/f2/f2-b13-off-attack-1 $HH/f2/f2-wu-b13-* $HH/f2/f2-comp-b13-stock-* $HH/f2/f2-comp-b13j-stock-* $HH/f2/f2-h13-measure-1
P --scope COMB  $HH/f2/f2-comb-c1-*
P --scope COMP-B8 $HH/f2/f2-comp-b8-stock-*
P --scope COMP-C1 $HH/f2/f2-comp-c1-stock-* $HH/f2/f2-c1-reach-stock-1
# smoke runs (mixed H-B13 + H-B8 sequences; held threshold of H-B8, as smoke7 used)
P --scope H-B8  $(ls -d $HH/smoke/smoke*-*/ | grep -v -E 'smoke4-d1-(20k|296k)|smoke4-off-20k|smoke5-d1-c1|smoke6-a2-d1-296k')
P --scope H-B13 $HH/smoke/smoke4-d1-20k $HH/smoke/smoke4-d1-296k $HH/smoke/smoke4-off-20k $HH/smoke/smoke6-a2-d1-296k
P --scope COMP-C1 $HH/smoke/smoke5-d1-c1
python3 -I "$A/decide.py" --results "$O" --budget "$B" --out "$A/dry-run"
python3 -I "$A/dry-run/coverage.py" "$O" > "$A/dry-run/coverage.md"
# format exercise of decide.py's complete-arm paths on filed STOCK runs under substituted names (verdicts meaningless)
mkdir -p "$A/dry-run/alias"
python3 -I "$A/dry-run/alias-plan.py" "$A/plan-hadoop.json" "$A/dry-run/alias/plan-alias.json"
python3 -I "$A/decide.py" --results "$O" --budget "$B" --plan "$A/dry-run/alias/plan-alias.json" --out "$A/dry-run/alias"
