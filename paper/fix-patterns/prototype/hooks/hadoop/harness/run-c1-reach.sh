#!/bin/bash
# A18 H-C1 reachability on the NodeManager (AMENDMENT-A1; F2, STOCK): do stalled frames on the NM's own IPC server
# allocate the declared buffer? c connections x frame bytes against C1PORT (default 8040, the localizer), then the
# heap (jstat OU, GC.heap_info, a class histogram = full GC that keeps live buffers), then close and histogram again.
# Env: RUN MODE [C1N=3] [C1LEN=134217728] [C1PORT=8040] [HEAP=2g]
set -u
RUN=${RUN:?}; MODE=${MODE:?}; C1N=${C1N:-3}; C1LEN=${C1LEN:-134217728}
. ${HN:-/mydata/jingsong-oom/a18-proto/harness}/lib.sh
cluster_setup
log "RUN=$RUN case=H-C1-reach MODE=$MODE HEAP=$HEAP C1N=$C1N C1LEN=$C1LEN C1PORT=${C1PORT:-8040}"
cluster_start
instruments_start
log "baseline 20 s"; sleep 20
histo before
jcmd $PID GC.heap_info > $R/heapinfo-before.txt 2>&1
log "jstat before: $(tail -1 $R/jstat.log)"
c1_attack_start $C1N $C1LEN 120
c1_attack_wait_sent 120
sleep 10
jcmd $PID GC.heap_info > $R/heapinfo-held.txt 2>&1
log "jstat held: $(tail -1 $R/jstat.log); ledger: $(ledger_row)"
alive && histo held
c1_attack_stop
sleep 10
alive && histo closed
log "jstat closed: $(tail -1 $R/jstat.log); ledger: $(ledger_row)"
cluster_stop
