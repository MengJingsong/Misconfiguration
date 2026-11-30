#!/usr/bin/env bash
# Local driver: B3e matrix runs 1-6, one ssh per run, in order; harness rule of results §1.2 for the run-5 contingency.
set -uo pipefail
R=/mydata/jingsong-cass-s4/o64/harness/run-b3.sh
go() { ssh ms0640 "bash $R $*" || { echo "B3-RUN-FAILED $*"; exit 1; }; }
# run 1 done (DV-2)
go 2 stock 64 1 2 none
go 3 stock 128 1 2 none
go 4 stock 64 2 2 none
go 5 stock 64 1 1 3s
F=$(ssh ms0640 'f=$(ls -d /mydata/jingsong-cass-s4/o64/run1/b3/r5-*-3s)/inPut.txt; awk "{n++} \$1>=1{k++} END{printf \"%d %d\", k, n}" $f')
set -- $F; echo "RUN5-3s inPut >=1: $1 of $2"
THR=3s
if [ $(( $1 * 2 )) -lt $2 ]; then echo "RUN5 fraction < 50 %: repeat run 5 with 10 s (harness rule)"; THR=10s; go 5 stock 64 1 1 10s; fi
go 6 unbounded 64 1 1 $THR
echo B3-ALL-DONE
