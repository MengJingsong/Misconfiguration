#!/usr/bin/env bash
# B12 A11 excerpt.sh <run-id> -> a small text excerpt of a run (run on the node; adapted from stage 2's)
R=/mydata/jingsong-oom/a11-B12/runs/$1
echo "### $1 (pc34, x86_64). Full logs on the node: $R"
grep -v "JVM Arguments" $R/summary.txt
echo "### verdict.json"; cat $R/verdict.json 2>/dev/null | python3 -c "import json,sys;o=json.load(sys.stdin);o.pop('histos',None);print(json.dumps(o))" 2>/dev/null
echo "### histograms (verdict.py histo)"; for f in $R/histo-*.json; do [ -e "$f" ] && { echo "$(basename $f): $(cat $f | tr -d '\n ')"; }; done
python3 -I /mydata/jingsong-oom/a11-B12/harness/verdict.py run $R x x 2>/dev/null | python3 -c "import json,sys;[print(k,v) for k,v in json.load(sys.stdin)['histos'].items()]" 2>/dev/null
echo "### histo-near.meta"; cat $R/histo-near.meta 2>/dev/null
echo "### driver"; grep -vE "^(paxos|memtable|native|key_|counter|commitlog|cas_|read_|write_)" $R/driver.txt | grep -v "^-rw\|^total\|^d" | head -40
echo "### client # lines"; grep "^#" $R/client.txt
echo "### client per-second (every 60th line)"; awk 'NR%60==3' $R/client.txt | head -150
echo "### first errors"; head -5 $R/errors.txt 2>/dev/null; cat $R/errcounts.txt 2>/dev/null | head -5
echo "### metrics.txt (last 3)"; tail -3 $R/metrics.txt
echo "### milestone memtable/keycache/df lines"; grep -E "^==|MemtableOnHeap|AllMemtables|Key Cache|Heap Memory|df_mydata|SSTable count" $R/milestones.txt
echo "### Full GCs (gc.log.pauses, every 10th)"; grep "Pause Full" $R/gc.log.pauses | awk 'NR%10==1' | cut -c1-31,95-220 | head -80
echo "### last 15 pauses"; grep "Pause" $R/gc.log.pauses | tail -15 | cut -c1-31,95-220
echo "### memtable pool cleaner (system.log)"; grep -h "Used total" $R/system.log* 2>/dev/null | cut -c1-60,150-260 | tail -20
echo "### OOM lines (stdout/system.log)"; grep -n "java.lang.OutOfMemoryError\|Dumping heap\|Heap dump file\|kill -9" $R/stdout.txt | grep -v "JVM Arguments" | cut -c1-200 | head -8; grep -h -B2 -A12 "ERROR.*OutOfMemory\|ERROR.*JVMStability\|Exception in thread.*OutOfMemory" $R/system.log* 2>/dev/null | cut -c1-220 | head -30
echo "### dump analysis"; head -40 $R/analyze.txt 2>/dev/null | cut -c1-200
echo "### last heap_info"; tail -1 $R/heapinfo.txt | cut -c1-220
echo "### resolved flags / settings"; grep -oE "MaxHeapSize=[0-9]+|MaxDirectMemorySize=[0-9]+|UseG1GC|ParallelGCThreads=[0-9]+" $R/vm-flags.txt | sort -u; grep -E "paxos_cache_size|paxos_variant|memtable_heap_space" $R/settings.txt
