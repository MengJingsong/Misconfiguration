#!/usr/bin/env bash
# Order 82: freeze = sha256 of case-amended.md after A1-A9, before any reading of run 1; analysis scripts hashed.
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
cd "$W"
mkdir -p run1
sha256sum harness/analyze_unit.py harness/analyze_cluster.py harness/known_answer.py harness/TestO82MultiResponseCap.java \
  harness/MultiGetProbe.java harness/Hold.java harness/hold.btm.in harness/unit-run.sh harness/cluster-run.sh harness/amend.py harness/chain.sh \
  > run1/analysis-scripts-at-freeze.sha256
cp case-amended.md run1/case-amended.FROZEN.md; chmod 444 run1/case-amended.FROZEN.md
{ echo "frozen sha256 $(sha256sum case-amended.md | cut -d' ' -f1)  case-amended.md"
  echo "as-filed sha256 $(sha256sum case-as-filed.md | cut -d' ' -f1)"
  echo "node0 $(date '+%F %T %Z') epoch $(date +%s)"
  echo "pc99 $(ssh pc99 "date '+%F %T %Z'")"
  echo "UTC $(date -u '+%F %T UTC')"
  echo "no reading of run 1 exists: $(ssh pc99 'ls /mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1/unit/main /mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1/cluster/run 2>&1 | head -2')"
} | tee run1/FREEZE.txt
