#!/usr/bin/env bash
# Runs a sequence of cluster arms ON the node: cluster-seq.sh <prefix> <W> <hold> <load:yes|no> <F> [<F> ...]
# For each F: start the daemons with F, (first time: load), one arm, stop the daemons.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2-run1
C=$R/harness/cluster-run.sh
PFX=${1:?prefix}; W=${2:?W}; HOLD=${3:?hold}; LOAD=${4:?load}; shift 4
mkdir -p $R/arms
LOG=$R/arms/$PFX-seq.log
{
  echo "=== $(date) $(hostname -s) seq $PFX W=$W HOLD=$HOLD LOAD=$LOAD Fs=$*"
  for F in "$@"; do
    $C start $F
    if [ "$LOAD" = yes ]; then $C load; LOAD=no; fi
    $C arm $PFX-F$F $F $W $HOLD
    $C stop
  done
  echo "=== done $(date)"
} > $LOG 2>&1
