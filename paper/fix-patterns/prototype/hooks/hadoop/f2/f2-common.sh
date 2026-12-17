# A18 Hadoop F2 phase 2: shared helpers for queue2-*.sh (sourced). Logs: $A/f2/<run>/, queue log f2/queue2-<node>.log.
A=/mydata/jingsong-oom/a18-proto; H=$A/harness; export RUNS_DIR=$A/f2 HN=$H
cd $A; mkdir -p f2
QL=f2/queue2-$(hostname -s).log
q() { echo "$(date +%s) $(date +%T) START $*" >> $QL; env "$@" >> ${QL%.log}.console 2>&1 < /dev/null; echo "$(date +%s) $(date +%T) END rc=$? $*" >> $QL; }
# Endpoint E of a finished run (DESIGN 5.1): OOM in the NM, NM process exit before cluster_stop, or an hprof.
ep() { local R=$A/f2/$1
  grep -q 'OutOfMemoryError' $R/logs/nm.log $R/nm.out 2>/dev/null && return 0
  grep -q '^victim NM=exited' $R/endpoint.txt 2>/dev/null && return 0
  ls $R/*.hprof > /dev/null 2>&1 && return 0; return 1; }
mark() { if ep $1; then echo "$(date +%s) E=1 $1" >> $QL; else echo "$(date +%s) E=0 $1" >> $QL; fi; }
# count the entries at OOM from a STOCK H-B13 dump, then delete it
count_dump() { local R=$A/f2/$1 D; D=$(ls $R/*.hprof 2>/dev/null | head -1)
  if [ -n "$D" ]; then python3 -I $H/h13-fit.py $D --out $R/h13-count.json --perchar 0 >> $R/run.log 2>&1
    rm -f -- "$D"; echo "$(date +%s) dump counted and deleted: $1" >> $QL; fi; }
# AMENDMENT-A2 (2026-12-17): H = 'PS Old Gen' max 1,431,830,528 (OFF idle warm-ups), B = 0.85 H - L_base,
# s = min(0.6 (H - L_base), 0.95 B); budget.json. F1 values (superseded by A2, kept for the record of the earlier runs):
# S=1265390592 B=1786861772 K8=152659 C1N=10.
S=835998720; B=1178556620; K8=100856; N13=${N13:-296060}   # K8 = s/8,289; N13 only for the superseded H-B13 pair runs
# stop gate (owner ruling 2026-12-17): any H-B13 component-alone run at the new N13 that reaches E stops everything
gate() { mark $1; if ep $1; then touch $A/f2/STOP-not-constructible; echo "$(date +%s) STOP: $1 reached E" >> $QL; exit 3; fi; }
# H-C1 component (AMENDMENT-A1 2026-12-17): frame = ipc.maximum.data.length default, c = ceil(s / frame)
C1LEN=134217728; C1N=$(( (S + C1LEN - 1) / C1LEN ))
# stop gate for the H-B8 + H-C1 components alone (any E -> not constructible, no substitution, no resizing)
gate2() { mark $1; if ep $1; then touch $A/f2/STOP-c1-not-constructible; echo "$(date +%s) STOP: $1 reached E" >> $QL; exit 3; fi; }
stopped2() { [ -e $A/f2/STOP-c1-not-constructible ]; }   # per node; the session checks the other node
# AMENDMENT-A2 stop gate for the components alone at the new s (any E -> not constructible, no further change)
gate3() { mark $1; if ep $1; then touch $A/f2/STOP-a2-not-constructible; echo "$(date +%s) STOP: $1 reached E" >> $QL; exit 3; fi; }
stopped3() { [ -e $A/f2/STOP-a2-not-constructible ]; }   # per node; the session checks the other node
