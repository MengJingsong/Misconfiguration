#!/usr/bin/env bash
# Known-answer inputs for analyze.py (order 21), run before the freeze. Fake readings built from the model:
# ka-ok -> both verdicts Confirmed; ka-bad -> both Refuted (D4 loaded at M=4194303; byte[D] live at M=D-1).
set -u
HERE=$(cd "$(dirname "$0")" && pwd); T=${1:-/tmp/o21-ka}; rm -rf $T; mkdir -p $T/ok/u $T/ok/c $T/bad/u $T/bad/c
u() {  # $1 dir, $2 outcome for D4@4194303
  d=$1
  { echo "DICTCAP-ENV test=A java=1.8.0_514 maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep; args=-Xmx2200m"
    echo "DICTCAP-W res=dictcap-4m.dict max=8192 outcome=REJECTED len=-1 allocB=99999 msg=Dictionary resource://dictcap/dictcap-4m.dict is too large, limit=8192"
    if [ "$2" = ok ]; then echo "DICTCAP-A res=dictcap-4m.dict max=4194303 outcome=REJECTED len=-1 allocB=8420000 msg=Dictionary resource://dictcap/dictcap-4m.dict is too large, limit=4194303"
    else echo "DICTCAP-A res=dictcap-4m.dict max=4194303 outcome=LOADED len=4194304 allocB=12600000"; fi
    echo "DICTCAP-A res=dictcap-4m.dict max=4194304 outcome=LOADED len=4194304 allocB=12610000"
    echo "DICTCAP-A res=dictcap-4m.dict max=8388608 outcome=LOADED len=4194304 allocB=12610000"
    echo "DICTCAP-A res=dictcap-4m.dict max=10485760 outcome=LOADED len=4194304 allocB=12610000"
    echo "DICTCAP-A res=dictcap-16m.dict max=4194304 outcome=REJECTED len=-1 allocB=8421000 msg=Dictionary resource://dictcap/dictcap-16m.dict is too large, limit=4194304"
    echo "DICTCAP-A res=dictcap-16m.dict max=10485760 outcome=REJECTED len=-1 allocB=33590000 msg=Dictionary resource://dictcap/dictcap-16m.dict is too large, limit=10485760"
    echo "DICTCAP-A res=dictcap-16m.dict max=33554432 outcome=LOADED len=16777216 allocB=50360000"; } > $d/unit-testA_boundary.txt
  echo "DICTCAP-B first: Dictionary resource://dictcap/dictcap-16m.dict is too large, limit=4194304
DICTCAP-B second: Dictionary resource://dictcap/dictcap-16m.dict is too large, limit=4194304
DICTCAP-B contains=false" > $d/unit-testB_firstConfFreezesLimit.txt
  echo "DICTCAP-C len=16777216 same=true contains=true retainedB=17000000 u0=1 u1=2 mxRetainedB=17100000" > $d/unit-testC_withinLimitRetained.txt
  echo "DICTCAP-E msg=Dictionary resource://dictcap/dictcap-16m.dict is too large, limit=10485760
DICTCAP-E contains=false retainedB=120000 u0=1 u1=2 mxRetainedB=300000" > $d/unit-testE_defaultRejects.txt
  echo "DICTCAP-D first=4194304 second=4194304" > $d/unit-testD_closureControl.txt
  for m in testA_boundary testB_firstConfFreezesLimit testC_withinLimitRetained testE_defaultRejects testD_closureControl; do
    echo "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 1.0 s - in x" > $d/counts-$m.txt; done
}
c() {  # $1 dir, $2 exact count at M=D-1
  d=$1
  s() { mkdir -p $d/$1; printf '%s\n' "label=$1" "M=$2" "loaded_D=$3" "loaded_any=$3" "toolarge=$4" "toolarge_limits=$5" "count=$6" "count_rc=0" \
     "hprof_exact_D=$7" "hprof_big=none" "hist_B=$8" "rss=1" "retry_lines=0" "failed_open=0" "corrupt_hfile=0" "codec_lines=1" "aborting=0" > $d/$1/summary.txt; }
  s M50331647 50331647 0 6 " 6 is too large, limit=50331647;" none "$2" 100000000
  s M50331648 50331648 1 0 "" "10000 row(s)" 1 152000000
  s Munset unset 0 6 " 6 is too large, limit=10485760;" none 0 101000000
  s M67108864 67108864 1 0 "" "10000 row(s)" 1 153000000
}
u $T/ok/u ok; c $T/ok/c 0; u $T/bad/u bad; c $T/bad/c 1
for k in ok bad; do echo "##### $k"; python3 -I $HERE/analyze.py unit $T/$k/u; python3 -I $HERE/analyze.py cluster $T/$k/c; done
