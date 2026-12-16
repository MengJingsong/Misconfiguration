#!/bin/bash
# A18 F2 measurement of the H-B13 D1 listing size (owner ruling 2026-12-16): shell and per-character bytes per entry.
# STOCK NodeManager (the unpatched distribution, $A18_BASE/hadoop-stock = a copy of the base distribution; made here
# if missing), HEAP 2g, HeapDumpOnOutOfMemoryError. One H-B13 attacker container makes N files whose names cycle
# through LENS characters (mixed lengths, so the per-character term can be fitted); its failure handling lists them
# and the NM OOMs inside the listing; the OOM dump is then parsed by h13-fit.py -> runs/$RUN/h13.json
# with "candidate" = the with_names pair (FileStatus graph + FileUtil.list's names; owner ruling 2026-12-16 v3) and
# "fs_graph_only" for the record. The candidate is written to runs/$RUN/h13-candidate.env (H13_SHELL=, H13_PERCHAR=);
# the owner freezes it at F2 and every later run passes it as H13_SHELL / H13_PERCHAR.
# Env: RUN [N=800000] [LENS=60,120,180,255] [HEAP=2g] [WAIT=900] [KEEPDUMP=0]
# Not run in step 1 (written for F2).
set -u
RUN=${RUN:?}; MODE=STOCK; N=${N:-800000}; LENS=${LENS:-60,120,180,255}; WAIT=${WAIT:-900}; KEEPDUMP=${KEEPDUMP:-0}; DUMP=1
A18_BASE=${A18_BASE:-/mydata/jingsong-oom/a18-proto}
BASEDIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
[ -d $A18_BASE/hadoop-stock ] || cp -a $BASEDIST $A18_BASE/hadoop-stock   # the base distribution is only read
. ${HN:-$A18_BASE/harness}/lib.sh
cluster_setup
log "RUN=$RUN H-B13 F2 measurement MODE=STOCK HEAP=$HEAP N=$N LENS=$LENS AMPCT=$AMPCT"
cluster_start
instruments_start
sleep 5
b13_attack_submit $N $LENS
b13_wait_handled $WAIT
# the dump is complete when the NM has exited or the file stops growing
for i in $(seq 600); do
  D=$(ls $R/*.hprof 2>/dev/null | head -1)
  if [ -n "$D" ]; then s1=$(stat -c %s $D); sleep 5; [ "$s1" = "$(stat -c %s $D)" ] && ! alive && break; [ "$s1" = "$(stat -c %s $D)" ] && break
  else alive || break; sleep 2; fi
done
cluster_stop
D=$(ls $R/*.hprof 2>/dev/null | head -1)
if [ -z "$D" ]; then log "NO DUMP: the listing did not OOM at N=$N (raise N)"; exit 3; fi
log "dump $D $(stat -c %s $D) B; fitting"
python3 -I $HN/h13-fit.py $D --out $R/h13.json 2>&1 | tee -a $R/run.log
[ "$KEEPDUMP" = 1 ] || { rm -f -- "$D"; log "dump deleted (KEEPDUMP=0)"; }
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); c=d["candidate"]; print("H13_SHELL=%d\nH13_PERCHAR=%s" % (c["shell"], c["perchar"]))' $R/h13.json > $R/h13-candidate.env 2>> $R/run.log
log "h13.json: $(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print("candidate(with_names)=%s fs_graph_only=%s n=%d r2=%.6f names=%s" % (d["candidate"], d["fs_graph_only"], d["n_entries"], d["r2"], d["names"]))' $R/h13.json 2>&1)"
log "candidate env: $(tr '\n' ' ' < $R/h13-candidate.env)"
