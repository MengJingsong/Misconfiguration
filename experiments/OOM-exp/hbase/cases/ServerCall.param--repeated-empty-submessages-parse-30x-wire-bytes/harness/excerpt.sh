#!/bin/bash
# Copy small per-run excerpts of hbase:B4 runs to B4/excerpts/<run>/ (then rsync'd to the case folder's logs/).
B=/mydata/jingsong-oom-hbase/B4
for R in "$@"; do
  r=$(basename $R); E=$B/excerpts/$r; mkdir -p $E
  for f in run.log client.log endpoint.txt conf-extract.txt conf-diff.txt vmflags.txt daemons.txt cgroup.txt env.txt cal.out; do
    [ -f $R/$f ] && cp $R/$f $E/; done
  [ -f $R/client.log ] && grep -av " CONNECT " $R/client.log > $E/client.log
  for h in histo-pre histo-post histo-idle histo-ready; do [ -f $R/$h.txt ] && head -25 $R/$h.txt > $E/$h.head.txt; done
  [ -f $R/dhist.txt ] && grep -E "^# t|QualifierValue$|Ljava.lang.Object;$" $R/dhist.txt > $E/dhist.qv.txt
  VP=$(sed -n 's/.*VPID=\([0-9]*\).*/\1/p' $R/run.log | head -1)
  for g in $R/logs/gc-*-pid$VP.log $R/gc-cal.log; do [ -f $g ] || continue
    grep -vE "^ +[0-9]+: +[0-9]+ +[0-9]+ |^ num|^---|^Total " $g | tail -40 | cut -c1-400 > $E/$(basename $g .log).tail.txt
    grep -m1 -B2 -A14 " num     #instances" $g > /dev/null 2>&1 && awk '/num +#instances/{c++} c==1' $g | head -16 > $E/$(basename $g .log).histo-first.txt
    awk '/num +#instances/{c++} END{}' $g >/dev/null; done
  for v in $R/logs/*-vm-pid$VP.log; do [ -f $v ] && { sed -n '/^#$/,$p' $v | sed 's/&quot;/"/g' > $E/$(basename $v .log).oom.txt; }; done
  for e in $R/logs/hs_err_pid*.log; do [ -f $e ] && head -120 $e > $E/$(basename $e .log).head.txt; done
  if [ -d $R/jst ]; then
    for j in $R/jst/jstack-last-0.txt $R/jst/jstack-last-1.txt; do [ -f $j ] || continue
      { head -1 $j; awk 'BEGIN{RS="";ORS="\n\n"} /ProtobufUtil.mergeFrom/ && /processRequest/' $j | head -60; } > $E/$(basename $j .txt).parse.txt; done
    [ -f $R/jst/jst.jsonl ] && python3 - $R/jst/jst.jsonl > $E/jst.summary.txt <<'PY'
import json,sys
rows=[json.loads(x) for x in open(sys.argv[1]) if x.startswith("{")]
for r in rows:
    if "parse" in r: print(r["t"], r["nparse"], " ".join(sorted(p["thread"].replace("RS-EventLoopGroup-","EL") for p in r["parse"])))
    else: print(r["t"], json.dumps({k:v for k,v in r.items() if k!="t"}))
PY
  fi
  [ -f $R/observer.log ] && { head -3 $R/observer.log; echo ...; awk '$3!="OK"' $R/observer.log | head -5; echo ...; tail -5 $R/observer.log; } > $E/observer.excerpt.txt
  [ -f $R/sampler.jsonl ] && awk -v n=$(wc -l < $R/sampler.jsonl) 'n<=400 || NR%5==1' $R/sampler.jsonl > $E/sampler.jsonl  # every 5th sample in long runs
  [ -f $R/jstat.txt ] && { head -2 $R/jstat.txt; awk 'NR>2 && NR%20==0' $R/jstat.txt; tail -3 $R/jstat.txt; } > $E/jstat.every5s.txt
done
