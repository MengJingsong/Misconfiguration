#!/bin/bash
# C9 A11: copy small excerpts of one run from pc34 into ~/a11-runs/C9/run/<run-id>/ (full logs stay on
# pc34:/mydata/jingsong-oom/a11-C9/runs/<run-id>/). Derived from stage 2's excerpts.sh. usage: excerpts.sh <run-id>
set -u
R=$1
D=$HOME/a11-runs/C9/run/$R
RD=/mydata/jingsong-oom/a11-C9/runs/$R
mkdir -p "$D"
ssh pc34 "journalctl -k --since '-8h' 2>/dev/null | grep -i 'oom-kill\|out of memory\|Killed process' | tail -3; dmesg 2>/dev/null | grep -i 'oom-kill\|Killed process' | tail -3" > /tmp/c9-kern.$$ 2>&1
scp -q /tmp/c9-kern.$$ pc34:$RD/kernel-oom-grep.txt; cp /tmp/c9-kern.$$ "$D/kernel-oom-grep.txt"; rm -f /tmp/c9-kern.$$
ssh pc34 "cd $RD && python3 ../../h/c9a.py $RD > /dev/null 2>&1; python3 ../../h/c9_d1.py $RD > d1.txt 2>&1; true"
for f in summary.txt c9a.json d1.txt notes.txt vmflags.txt vm-command-line.txt jvmargs.txt launch-env.txt yaml.diff conf.diff \
         measure-lib.version snapshot-start.json direct-end.json compactionstats-start.txt trace.txt kernel-oom-grep.txt; do
  ssh pc34 "test -f $RD/$f && cat $RD/$f" > "$D/$f" 2>/dev/null || true
  [ -s "$D/$f" ] || rm -f "$D/$f"
done
ssh pc34 "cd $RD && cat client/client.txt 2>/dev/null" > "$D/client.txt"
ssh pc34 "cd $RD && n=\$(grep -n -m1 -E '^\s*(Caused by: )?java\.lang\.OutOfMemoryError' system.log | cut -d: -f1); if [ -n \"\$n\" ]; then sed -n \"\$((n-2)),\$((n+45))p\" system.log; echo ...; grep -n -m3 'Force heap space\|kill -9\|OnOutOfMemoryError' system.log; fi" > "$D/first-oom.txt"
[ -s "$D/first-oom.txt" ] || rm -f "$D/first-oom.txt"
ssh pc34 "cd $RD && grep -E '^\s*[0-9]+:\s+[0-9]+\s+[0-9]+\s+' system.log | head -40" > "$D/histogram-at-oom-top40.txt"
[ -s "$D/histogram-at-oom-top40.txt" ] || rm -f "$D/histogram-at-oom-top40.txt"
ssh pc34 "cd $RD && grep -E 'BigTableScanner|ThreadLocalReadAheadBuffer|java.nio.DirectByteBuffer' system.log | grep -E '^\s*[0-9]+:' | head -12" > "$D/histogram-holder-lines.txt"
[ -s "$D/histogram-holder-lines.txt" ] || rm -f "$D/histogram-holder-lines.txt"
ssh pc34 "cd $RD && t=\$(cat t_load.txt); head -1 samples.csv; awk -F, -v t=\$t 'NR>1 && \$1>=t-2000' samples.csv | tail -75" > "$D/samples-last15s.csv"
ssh pc34 "cd $RD && t=\$(cat t_load.txt); head -1 samples.csv; awk -F, -v t=\$t 'NR>1 && \$1>=t-12000 { s=int((\$1-t)/1000); if (s!=last) {print; last=s} }' samples.csv" > "$D/samples-1s.csv"
ssh pc34 "cd $RD && grep -h ' Pause ' gc.log* 2>/dev/null | sort | tail -25" > "$D/gc-pauses-tail.txt"
ssh pc34 "cd $RD && grep -h -E 'Global buffer pool|Starting listening for CQL|availableProcessors|Startup complete' system.log | head -5; grep -c 'Node configuration' system.log" > "$D/startup-lines.txt"
ssh pc34 "cd $RD && du -sh . | cut -f1" > "$D/rundir-size.txt"
ls "$D"
