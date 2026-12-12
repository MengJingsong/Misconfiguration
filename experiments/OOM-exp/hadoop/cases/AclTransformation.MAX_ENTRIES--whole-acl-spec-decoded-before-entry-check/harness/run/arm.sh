#!/usr/bin/env bash
# arm.sh RUN XMX ACLS(true|false) OVERLAY(0|1) EXTRA_PROPS DUMP(0|1) HOLD_S PHASE...
# PHASE is "args for AclFlood" (one attacker process, blocking, timeout 300 s) or "SEARCH <args>" (upward N-search on the
# same NameNode: N = 1,2,3,4,6,8,10, each step --conns N --calls 3 --duration 180, stop after the first step with first_oom).
. /tmp/yang-oom/runs/B40/lib.sh
RUN=$1; XMX=$2; ACLS=$3; OVL=$4; EXTRA=$5; DUMP=$6; HOLD=$7; shift 7
R=$B40/runs/$RUN
outs() { vm_stat | awk '/Swapouts/{print $2}'; }
ins()  { vm_stat | awk '/Swapins/{print $2}'; }
avail() { vm_stat | awk '/Pages (free|inactive|speculative)/{s+=$3} END{printf "%.2f", s*16384/1073741824}'; }
SW0="$(sysctl -n vm.swapusage)"; O0=$(outs); I0=$(ins); AVAIL0=$(avail)
T0=$(date +%s)
nn_start $RUN $XMX $ACLS $OVL "$EXTRA" $DUMP || { echo "NN START FAILED"; exit 1; }
PIDNN=$(cat $R/nn.pid)
probe_start $RUN; sleep 30
RUNATT() { timeout 300 env HADOOP_USER_NAME=mallory java -Xmx512m -cp $B40/build:$CP AclFlood --host localhost --port 8020 --user mallory --path /user/mallory "$@"; }
k=0
for ph in "$@"; do
  k=$((k+1)); t=$(date +%s)
  if [[ "$ph" == SEARCH* ]]; then
    args="${ph#SEARCH }"
    # Stop rule (fixed 2026-12-12): the attacker only sees a broken pipe once the NameNode dies, so the stop is judged
    # from the NameNode log (new OutOfMemoryError lines), not from the attacker's output. After the first OOM, 5 more
    # calls at the same N if the NameNode is still up and the OOM was not the Reader thread (design §2.5 / §2.7).
    NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null | head -1)
    for N in 1 2 3 4 6 8 10; do
      OOM0=$(grep -c 'OutOfMemoryError' "$NNLOG" 2>/dev/null); OOM0=${OOM0:-0}
      timeout 200 env HADOOP_USER_NAME=mallory java -Xmx512m -cp $B40/build:$CP AclFlood --host localhost --port 8020 --user mallory --path /user/mallory $args --conns $N --calls 3 --duration 180 > $R/search-N$N.jsonl 2> $R/search-N$N.err
      rc=$?
      sleep 15   # the NameNode logs an OOM up to ~10 s after the client gives up
      OOM1=$(grep -c 'OutOfMemoryError' "$NNLOG" 2>/dev/null); OOM1=${OOM1:-0}
      echo "search step N=$N exit $rc at $(date +%T) nn_oom=$OOM0->$OOM1" >> $R/phases.txt
      if [ "$OOM1" -gt "$OOM0" ] || grep -q first_oom $R/search-N$N.jsonl; then
        echo "search: first OOM at N=$N (NameNode log)" >> $R/phases.txt
        if ps -p $PIDNN >/dev/null 2>&1 && ! grep -q 'Bug in read selector' "$NNLOG"; then
          RUNATT $args --conns $N --calls 5 --duration 180 > $R/search-N$N-after.jsonl 2> $R/search-N$N-after.err
          echo "search: 5 more calls at N=$N, exit $?" >> $R/phases.txt
        else
          echo "search: NameNode gone or Reader-thread OOM; no further calls" >> $R/phases.txt
        fi
        break
      fi
    done
  else
    RUNATT $ph > $R/attacker-p$k.jsonl 2> $R/attacker-p$k.err
  fi
  echo "phase $k exit $? wall $(( $(date +%s) - t )) s" >> $R/phases.txt
done
sleep $HOLD; probe_stop $RUN
nn_stop $RUN
if ps -p $PIDNN >/dev/null 2>&1; then echo "NN still alive after stop; kill -9" >> $R/phases.txt; kill -9 $PIDNN; sleep 2; fi
ps -axo pid,command | grep -E "java .*(namenode\.NameNode|AclFlood|NnProbe)" | grep -v grep > $R/leftover.txt; echo "leftover java after run: $(wc -l < $R/leftover.txt | tr -d ' ')" >> $R/phases.txt
O1=$(outs); I1=$(ins); SW1="$(sysctl -n vm.swapusage)"; AVAIL1=$(avail)
echo "run=$RUN xmx=$XMX acls=$ACLS overlay=$OVL extra=[$EXTRA] dump=$DUMP wall_s=$(( $(date +%s) - T0 ))" > $R/summary.env
echo "swapouts_before=$O0 after=$O1 swapins_before=$I0 after=$I1" >> $R/summary.env
echo "swap_before=[$SW0]" >> $R/summary.env; echo "swap_after=[$SW1]" >> $R/summary.env
echo "available_GiB_before=$AVAIL0 after=$AVAIL1 (free+inactive+speculative)" >> $R/summary.env
for f in $R/*.hprof; do [ -f "$f" ] || continue; echo "dump $(basename $f) bytes=$(stat -f %z $f) sha256_16=$(shasum -a 256 $f | cut -c1-16)" >> $R/summary.env; python3 -I $B40/src/harness/hprof-histo.py $f --top 15 > $f.histo.txt 2>&1; rm -f $f; done
rm -rf $R/name $R/tmp
echo done
