#!/usr/bin/env bash
# Order 70: freeze = sha256 of case-amended.md after A1-A9, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
cd "$W"
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestChunkPoolTuneRelease.java \
  harness/unit-run.sh harness/cluster-run.sh harness/chain.sh harness/flush.rb harness/tuner/o70/StepDownTuner.java \
  harness/amend.py harness/push.sh > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc82 $(ssh pc82 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc82 "ls $R/unit/main $R/cluster/main 2>&1 | head -2")"
} | tee run1/FREEZE.txt
