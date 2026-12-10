#!/usr/bin/env bash
# Order 85: freeze = sha256 of case-amended.md after A1-A5, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
R=/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1
cd "$W"
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestGlobalMemStoreLimitCap.java \
  harness/SlowFlushObserver.java harness/unit-run.sh harness/cluster-run.sh harness/chain.sh harness/push.sh > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc99 $(ssh pc99 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc99 "ls $R/unit/main $R/cluster/main 2>&1 | head -2")"
  echo "node copies of the harness equal: $(ssh pc99 "cd $R && sha256sum -c --quiet" < run1/analysis-scripts-at-freeze.sha256 2>&1 | tr '\n' ' ' || true)"
} | tee run1/FREEZE.txt
