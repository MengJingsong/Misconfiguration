#!/usr/bin/env bash
# Pre-freeze instrument checks (values not in the run: 4 MiB and 64 MiB, 3 waves). Unit then cluster, never overlapping.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
H=$R/harness
$H/unit-run.sh instcheck PF-direct
$H/unit-run.sh instcheckMaster4M PF-vm4M
$H/unit-run.sh instcheckMaster64M PF-vm64M
$H/cluster-run.sh 4194304 PF-4M 3
$H/cluster-run.sh 67108864 PF-64M 3
echo PREFREEZE-DONE
