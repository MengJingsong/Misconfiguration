#!/bin/bash
# C7 chain driver: waits for the running batch (DRIVER.pid) to end, then the upward search H one heap at a time,
# stopping at the first heap whose run does not end in an RS exit (design §2.9: that heap is the boundary), then the
# first six D-arm runs (td-1, cd-1, id-1, td-2, cd-2, id-2; spec-d1.txt). The T-D fallback decision (§2.6) and the
# remaining D runs are taken after reading td-1/td-2. Usage: chain.sh
BASE=/mydata/jingsong-oom-hbase/C7
echo $$ > $BASE/CHAIN.pid
while [ -e $BASE/DRIVER.pid ] && kill -0 $(cat $BASE/DRIVER.pid) 2>/dev/null; do sleep 10; done
grep -v '^#' $BASE/harness/spec-h.txt | while read -r line; do
  [ -z "$line" ] && continue
  [ -e $BASE/STOP ] && break
  RUN=$(echo "$line" | grep -o 'RUN=[^ ]*' | cut -d= -f2)
  echo "$line" > $BASE/spec-$RUN.txt
  bash $BASE/harness/batch.sh $BASE/spec-$RUN.txt < /dev/null
  if ! grep -q 'RS process gone' $BASE/runs/$RUN/run.log; then
    echo "$(date) chain: $RUN did not end in an RS exit; H search stops (boundary)" >> $BASE/batch.log; break
  fi
done
[ -e $BASE/STOP ] && { rm -f $BASE/CHAIN.pid; exit 0; }
grep -E 'RUN=(td-1|cd-1|id-1|td-2|cd-2|id-2) ' $BASE/harness/spec-d.txt > $BASE/spec-d1.txt
bash $BASE/harness/batch.sh $BASE/spec-d1.txt < /dev/null
echo "$(date) chain done" >> $BASE/batch.log
rm -f $BASE/CHAIN.pid
