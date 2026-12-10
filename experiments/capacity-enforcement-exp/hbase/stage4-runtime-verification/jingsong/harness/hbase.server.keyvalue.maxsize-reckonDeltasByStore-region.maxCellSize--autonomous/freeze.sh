#!/usr/bin/env bash
# Order 76: freeze = sha256 of case-amended.md after A1-A6, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
cd "$W"
R=/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize-run1
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestAppendCellSizeCap.java \
  harness/AppendLoop.java harness/unit-run.sh harness/cluster-run.sh harness/chain.sh harness/amend.py \
  harness/measure-lib.version > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc75 $(ssh pc75 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc75 "ls $R/unit/main $R/cluster/run 2>&1 | head -2")"
} | tee run1/FREEZE.txt
