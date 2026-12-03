#!/bin/bash
# Supplementary run Bs (T16, same script as B) with the post-compaction Level-trace poke; starts after the main driver ends.
R=/mydata/jingsong-cass-s4/o238
for i in $(seq 1 360); do grep -q 'DRIVER DONE' $R/cluster/driver-summary.log 2>/dev/null && break; sleep 5; done
grep -q 'DRIVER DONE' $R/cluster/driver-summary.log || exit 1
grep -q 'run P rc=0' $R/cluster/driver-summary.log || { echo "P failed; Bs not started" >> $R/cluster/driver-summary.log; exit 1; }
echo $$ > /mydata/s4/DRIVER-jingsong-c238.pid
mkdir -p $R/cluster/Bs/readings
bash $R/harness/poke-levels.sh Bs &
bash $R/harness/run-cluster.sh Bs T16 > $R/cluster/Bs-driver.log 2>&1
echo "run Bs rc=$? $(date)" >> $R/cluster/driver-summary.log
wait
echo "DRIVER-Bs DONE $(date)" >> $R/cluster/driver-summary.log
rm -f /mydata/s4/DRIVER-jingsong-c238.pid
