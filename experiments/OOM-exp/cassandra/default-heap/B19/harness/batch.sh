#!/usr/bin/env bash
# A17 B19 batch (frozen order): D-T-1, D-C-1, D-T-2, D-T-3; each from a clean regenerated node at the shipped default
# budget (XMX=default: MAX_HEAP_SIZE unset), DUMP=1 (shipped HeapDumpOnOutOfMemoryError kept).
# After each arm: verdict.py -> verdict.json; a dump (if any) -> hprofhist.txt + oome-thread.txt, then the dump is deleted.
#   batch.sh   (log: runs/batch.log)
R=/mydata/jingsong-oom/a17-B19; H=$R/h; RUNS=$R/runs
grep -q "jingsong-a17 B19" /mydata/s4/NODE-LOCK/owner || { echo "LOCK NOT OURS"; exit 1; }
sha256sum $H/verdict.py $H/b19peaks.py $H/hprofhist.py $H/hprof_oome_thread.py $H/arm.sh $H/ctl.sh $H/B19Client.java $H/B19Sample.java
for spec in "D-T-1|bogus 2040109465|DT" "D-C-1|bogus 67108864|DC" "D-T-2|bogus 2040109465|DT" "D-T-3|bogus 2040109465|DT"; do
  IFS='|' read -r name kind role <<< "$spec"
  [ -e $R/STOP ] && { echo "STOP present before $name"; break; }
  echo "$(date '+%F %T %Z') START $name [$kind]"
  bash $H/arm.sh "$name" "$kind" default 1
  python3 -I $H/verdict.py $RUNS/$name $role > $RUNS/$name/verdict.json; cat $RUNS/$name/verdict.json
  for f in $RUNS/$name/*.hprof; do [ -e "$f" ] || continue
    ls -la "$f" > $RUNS/$name/hprof.ls; sha256sum "$f" >> $RUNS/$name/hprof.ls
    taskset -c 6-7 python3 -I $H/hprofhist.py "$f" 30 > $RUNS/$name/hprofhist.txt 2>&1
    taskset -c 6-7 python3 -I $H/hprof_oome_thread.py "$f" 30 > $RUNS/$name/oome-thread.txt 2>&1
    rm -f "$f"; echo "dump analysed and deleted: $f"
  done
  echo "$(date '+%F %T %Z') END $name"
done
python3 -I $H/verdict.py --category $RUNS | tee $RUNS/category.json
echo BATCH_DONE
