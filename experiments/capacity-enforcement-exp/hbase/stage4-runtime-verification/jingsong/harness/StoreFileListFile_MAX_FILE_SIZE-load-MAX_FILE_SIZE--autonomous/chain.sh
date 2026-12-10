#!/bin/bash
# o102 run 1: unit tier, then cluster tier, one after the other (never overlapping). Runs ON pc72.
RUN=/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1
echo "== $(date -u +%FT%TZ) chain start"
"$RUN/harness/run-unit.sh" run
echo "== $(date -u +%FT%TZ) unit done"
"$RUN/harness/run-cluster.sh" run
echo "== $(date -u +%FT%TZ) chain done"
