#!/bin/bash
cd /mydata/jingsong-cass-s4/o205-run2
for t in C5:C5r2 C5:C5r3 C1:C1r2 C2:C2r2 C1:C1r3 C2:C2r3; do ./cl.sh ${t%%:*} ${t##*:}; grep -q "CL-${t##*:}-DONE" logs/cl-${t##*:}.log || { echo "FAIL $t"; break; }; done
echo REP-DONE
