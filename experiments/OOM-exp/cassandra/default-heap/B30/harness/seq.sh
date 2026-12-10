#!/usr/bin/env bash
# A17 B30 queue (DESIGN.FROZEN.md §5): DT-1, DC-1, DT-2, DT-3; post.sh after each; stops at the cutoff 09:30 EST.
W=/mydata/jingsong-oom/a17-B30; cd $W; exec >> runs/seq.log 2>&1
echo "seq start $(TZ=America/New_York date +%T) pid $$"
while read RID KIND JFR DUMP; do
  [ $(TZ=America/New_York date +%H%M) -ge 0930 ] && { echo "cutoff reached before $RID"; break; }
  echo "$(TZ=America/New_York date +%T) start $RID"
  CONNS=2 harness/run.sh $RID base auto $KIND $JFR $DUMP
  echo "$(TZ=America/New_York date +%T) run done $RID: $(grep class= runs/$RID/result.txt | tail -1)"
  harness/post.sh runs/$RID
  echo "$(TZ=America/New_York date +%T) post done $RID; $(cat runs/$RID/post.txt | tr '\n' ' ')"
  sleep 10
done <<Q
DT-1 FMAX 0 1
DC-1 FH30 1 0
DT-2 FMAX 0 1
DT-3 FMAX 0 1
Q
echo "SEQ DONE $(TZ=America/New_York date +%T)"
