#!/usr/bin/env bash
# Order 79: freeze = sha256 of case-amended.md after A1-A9, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
cd "$W"
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestHeapMemoryManager.java \
  harness/O79Probe.snippet.java harness/unit-run.sh harness/cluster-run.sh harness/chain.sh harness/push.sh \
  harness/flush-compact.rb harness/compaction-state.rb harness/tuner/o79/FixedProposalTuner.java harness/amend.py \
  harness/amendments/A*.md harness/measure-lib.version > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc82 $(ssh pc82 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc82 "ls -d $R/unit/main $R/cluster/main 2>&1 | head -2")"
} | tee run1/FREEZE.txt
