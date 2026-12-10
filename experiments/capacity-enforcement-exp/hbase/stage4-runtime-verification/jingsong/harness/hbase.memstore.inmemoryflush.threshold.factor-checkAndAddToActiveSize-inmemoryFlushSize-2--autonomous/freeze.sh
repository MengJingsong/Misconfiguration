#!/usr/bin/env bash
# Order 72: freeze = sha256 of case-amended.md after A1-A6, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1
cd "$W"
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestInMemoryFlushThresholdBound.java \
  harness/unit-run.sh harness/cluster-run.sh harness/chain.sh harness/push.sh > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc72 $(ssh pc72 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc72 "ls $R/unit/main $R/cluster/main 2>&1 | head -2")"
  echo "node copies of the harness equal: $(ssh pc72 "cd $R/harness && sha256sum -c --quiet" < run1/analysis-scripts-at-freeze.sha256 2>&1 | sed 's#harness/##' | tr '\n' ' ' || true)"
} | tee run1/FREEZE.txt
