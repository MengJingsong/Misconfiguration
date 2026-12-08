#!/usr/bin/env bash
# U20 post-processing of one run dir (2026-12-08; U18's post.sh adapted): dump -> HprofScan (bytes per class) + OOM thread,
# size, sha256 prefix, then delete the dump; gc.log excerpts; system.log counts; DNS names seen during the run.
R=$1; H=/mydata/s4/u20/harness
for f in $R/*.hprof; do [ -e "$f" ] || continue
  echo "dump $(basename $f) size=$(stat -c %s $f) sha256=$(sha256sum $f | cut -c1-16)" >> $R/post.txt
  python3 -I $H/hprof_oome_thread.py "$f" 14 > $R/oome-thread.txt 2>&1
  java -Xmx24g -cp $H HprofScan "$f" org.apache.cassandra.net.InboundMessageHandlers org.apache.cassandra.metrics.InternodeInboundMetrics org.apache.cassandra.net.InboundCounters > $R/hprofscan.txt 2>&1
  rm -f "$f"; done
G=$R/logs/gc.log
[ -f $G ] && { grep -E "Pause (Full|Young|Remark)|To-space|OutOfMemory" $R/logs/gc.log* | tail -40 > $R/gc-tail.txt; grep -c "Pause Full" $R/logs/gc.log* > $R/gc-fullcount.txt; }
python3 -I $H/gcshare.py $R/logs 30 > $R/gcshare.txt 2>&1
allog(){ for f in $R/logs/$1*; do [ -f "$f" ] || continue; case $f in *.zip) unzip -p "$f";; *.gz) zcat "$f";; *) cat "$f";; esac; done; }  # rolled logback files are zipped
{ echo "connlines $(allog system.log | grep -c 'messaging connection established') (all rolled files)"
  echo "u20diag_debug $(allog debug.log | grep -c 'U20 diagnostic: released inbound handlers of') (all rolled files)"
  echo "warn_error $(cat $R/logs/system.log* 2>/dev/null | grep -c -E '^(WARN|ERROR)')"
  cat $R/logs/system.log* 2>/dev/null | grep -E '^(WARN|ERROR)' | cut -c1-220 | sort | uniq -c | sort -rn | head -15; } > $R/system-counts.txt
cat $R/logs/system.log* 2>/dev/null | grep -E 'messaging connection established' | head -3 > $R/system-excerpt.txt
cat $R/logs/system.log* 2>/dev/null | grep -E 'OutOfMemory|JVMStabilityInspector|U20 diagnostic' | head -10 >> $R/system-excerpt.txt
cat $R/logs/debug.log* 2>/dev/null | grep -m3 'U20 diagnostic' >> $R/system-excerpt.txt
grep -n -E "OutOfMemoryError|Dumping heap|Heap dump file|kill -9|Terminating due to" $R/stdout.log > $R/stdout-oom.txt 2>/dev/null
t0=$(head -1 $R/driver.txt | cut -d' ' -f1); t1=$(tail -1 $R/driver.txt | cut -d' ' -f1)
python3 -I - "$t0" "$t1" /mydata/s4/u20/dns/dns.txt > $R/dns-run.txt <<'PY'
import sys, datetime, re
t0, t1 = int(sys.argv[1]) / 1000, int(sys.argv[2]) / 1000; c = {}
for l in open(sys.argv[3]):
    try: t = datetime.datetime.strptime(l[:26], '%Y-%m-%d %H:%M:%S.%f').timestamp()
    except ValueError: continue
    if not (t0 <= t <= t1) or ' In ' not in l and ' Out ' not in l or '127.0.0.53.53:' not in l: continue
    m = re.search(r' (A|AAAA|PTR)\? (\S+)', l)
    if m: c[m.group(1) + ' ' + m.group(2)] = c.get(m.group(1) + ' ' + m.group(2), 0) + 1
tn = sum(v for k, v in c.items() if re.search(r'(2\.0\.192|100\.51\.198|113\.0\.203)\.in-addr|^(A|AAAA) (192\.0\.2|198\.51\.100|203\.0\.113)\.', k))
print('dns queries to the local resolver during the run: %d; naming a TEST-NET address: %d' % (sum(c.values()), tn))
for k, v in sorted(c.items(), key=lambda x: -x[1]): print('  %d %s' % (v, k))
PY
for t in $R/tdump-*.txt; do [ -f "$t" ] || continue   # event-loop stacks: top 5 frames of RUNNABLE Messaging-EventLoop threads
  awk '/^"/{name=$0; st=""; n=0; split("", fr); ev=(name ~ /Messaging-EventLoop/)} /java.lang.Thread.State: RUNNABLE/{st="R"} /^\tat /{if(ev && st=="R" && n<5){fr[n++]=$2}} /^$/{if(ev && st=="R" && n>0){k=fr[0]" < "fr[1]" < "fr[2]" < "fr[3]" < "fr[4]; c[k]++}; ev=0; n=0} END{for(k in c) print c[k], k}' "$t" | sort -rn | head -8 > "${t%.txt}-eventloop.txt"
  grep -c '"Messaging-EventLoop' "$t" >> "${t%.txt}-eventloop.txt"; gzip -f "$t"; done
rm -rf $R/logs/debug.log* 2>/dev/null
echo POST_DONE >> $R/post.txt
