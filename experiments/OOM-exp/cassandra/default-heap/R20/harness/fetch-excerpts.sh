#!/usr/bin/env bash
# A17 R20 (local side; from stage 2's fetch-logs.sh): copy small excerpts of finished runs into ../run/<run>/
# (full logs stay on pc34:/mydata/jingsong-oom/a17-R20/runs/). Usage: fetch-excerpts.sh <run-id>...
D=$(cd "$(dirname "$0")/.." && pwd)/run; RR=/mydata/jingsong-oom/a17-R20/runs
for r in "$@"; do
  mkdir -p $D/$r
  ssh pc34 "cd $RR/$r && python3 -I ../../harness/gctl.py . > gc-windows.txt 2>&1; grep -h GCInspector system.log* | tail -12 > gcinspector-tail.txt; head -40 completions-*.txt > completions-head.txt 2>/dev/null; tail -15 client-*.txt > client-tail.txt 2>/dev/null; grep -h -E 'ERROR|OutOfMemory' system.log* | head -20 | cut -c1-400 > system-errors.txt; grep -E 'OutOfMemory|Dumping heap|Heap dump file|Executing|kill' stdout.txt | head -20 > stdout-oom.txt; awk 'NR%10==1' heapinfo.txt | cut -c1-400 > heapinfo-every30s.txt; true"
  for f in summary.txt driver.txt resolved.txt conf-md5.txt trigger.txt gc-windows.txt gcinspector-tail.txt completions-head.txt client-tail.txt system-errors.txt stdout-oom.txt threads.txt jmx.csv dump.txt oome-thread.txt histo.txt verdict.json vm-flags.txt vm-cmdline.txt jvmpy-base.json jvmpy-end.json heapinfo-every30s.txt df.txt; do
    scp -q pc34:$RR/$r/$f $D/$r/ 2>/dev/null
  done
  [ -s $D/$r/summary.txt ] && python3 -I -c "import re,sys;p=sys.argv[1];L=open(p).read().splitlines();n=0;o=[]
for l in L:
    if re.match(r'  resp \S+ t\+\S+ conn \d+ ',l):
        n+=1
        if n>20: continue
    o.append(l)
o.append('(excerpt: %d load-response lines, first 20 kept)'%n);open(p,'w').write('\n'.join(o)+'\n')" $D/$r/summary.txt
  [ -s $D/$r/jmx.csv ] && { head -3 $D/$r/jmx.csv; echo ...; awk 'NR%12==0' $D/$r/jmx.csv; echo ...; tail -5 $D/$r/jmx.csv; } > $D/$r/jmx-excerpt.txt; rm -f $D/$r/jmx.csv
  [ -s $D/$r/stdout-oom.txt ] || rm -f $D/$r/stdout-oom.txt
  ssh pc34 "cd $RR/$r && python3 -I - <<'EOF'
import glob,re
ev={};reg={}
pat=re.compile(r'GC\((\d+)\) (Pause [^\n]*?) (\d+)M->(\d+)M\(\d+M\) (\d+\.\d+)ms')
rp=re.compile(r'GC\((\d+)\) (Eden|Survivor|Old|Humongous) regions: (\d+)->(\d+)')
for f in glob.glob('gc.log*'):
    s=open(f,errors='replace').read()
    for m in pat.finditer(s): ev[int(m.group(1))]=(m.group(2),int(m.group(3)),int(m.group(4)),float(m.group(5)))
    for m in rp.finditer(s): reg.setdefault(int(m.group(1)),{})[m.group(2)]=int(m.group(4))
full=[g for g in sorted(ev) if 'Full' in ev[g][0] and ev[g][2]>=30157]
fr=[1984-sum(reg[g].values()) for g in full if g in reg]
hum=[reg[g].get('Humongous',0) for g in full if g in reg]
print('plateau Full GCs (after >= 30,157 MiB = 0.95 x heap) %d (GC ids %s..%s); free regions after Full GC: min %s max %s median %s; Humongous regions after Full GC: min %s max %s; after-GC MiB min %s max %s; pause s min %.2f max %.2f'%(len(full),full[0] if full else '-',full[-1] if full else '-',min(fr) if fr else '-',max(fr) if fr else '-',sorted(fr)[len(fr)//2] if fr else '-',min(hum) if hum else '-',max(hum) if hum else '-',min(ev[g][2] for g in full) if full else '-',max(ev[g][2] for g in full) if full else '-',min(ev[g][3] for g in full)/1000 if full else 0,max(ev[g][3] for g in full)/1000 if full else 0))
print('GC ids present %d (first %s, last %s); missing ids in range: %d'%(len(ev),min(ev) if ev else '-',max(ev) if ev else '-',(max(ev)-min(ev)+1-len(ev)) if ev else 0))
EOF" > $D/$r/fullgc-stats.txt
done
