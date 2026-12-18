#!/bin/bash
# A18 overhead benchmark: copy the package's run files to pc82 flat into $OH/harness and write NODE-MANIFEST.sha256
# there (same bytes and hashes as MANIFEST.sha256, flat names). Run from node0: bash harness/deploy.sh
# Copies: harness/{oh-lib.sh,oh-run.sh,oh-warmup.sh,w3-container.sh}, queue-oh.sh, overhead.py, oh-budget.json, and the
# four frozen analysis modules overhead.py imports (analysis-copy/, sha256-checked by overhead.py at import).
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd); AN=$HERE/../../analysis
OH=/mydata/jingsong-oom/a18-proto/overhead
T=$(mktemp -d); trap 'rm -rf $T' EXIT
mkdir -p $T/analysis-copy
cp $HERE/harness/oh-lib.sh $HERE/harness/oh-run.sh $HERE/harness/oh-warmup.sh $HERE/harness/w3-container.sh \
   $HERE/queue-oh.sh $HERE/overhead.py $HERE/oh-budget.json $T/
cp $AN/a18common.py $AN/held.py $AN/gccost.py $AN/probe.py $T/analysis-copy/
( cd $T && sha256sum oh-lib.sh oh-run.sh oh-warmup.sh w3-container.sh queue-oh.sh overhead.py oh-budget.json \
    analysis-copy/a18common.py analysis-copy/held.py analysis-copy/gccost.py analysis-copy/probe.py > NODE-MANIFEST.sha256 )
ssh pc82 "mkdir -p $OH/harness/analysis-copy"
scp -q -r $T/* pc82:$OH/harness/
ssh pc82 "cd $OH/harness && sha256sum -c --quiet NODE-MANIFEST.sha256 && echo deployed: \$(sha256sum NODE-MANIFEST.sha256)"
