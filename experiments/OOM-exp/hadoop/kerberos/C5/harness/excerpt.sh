#!/bin/bash
# C5 Kerberos arm: small per-run excerpts into $2/<run>/ (adapted from stage 2's excerpt.sh; full logs and dumps stay on pc26
# under /mydata/jingsong-oom/kerberos/C5/runs/<run>/). Usage: excerpt.sh <run dir> <out parent>
R=$1; OUT=$2/$(basename $1); mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/heapinfo-*.txt \
   $R/att-environ.txt $R/att-cmdline.txt $R/atk-classes.txt $R/nocred-bpid.txt $R/kinit-alice.log $R/data-size.txt $OUT/ 2>/dev/null
[ -d $R/atk-conf ] && mkdir -p $OUT/atk-conf && cp $R/atk-conf/*.xml $OUT/atk-conf/
[ -e $R/att-nnports.log ] && sort -k2,2 -u $R/att-nnports.log | sort -n > $OUT/att-nnports-unique.txt
for f in $R/dump-analysis-*.txt; do [ -e $f ] && grep -v '^ *$' $f | grep -v 'Object Query\|OQL\|All Classes' | head -150 > $OUT/$(basename $f); done
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f) && grep Total $f >> $OUT/$(basename $f); done
[ -e $R/stall.jsonl ] && grep -v '"ev":"trickle"\|"ev":"lease"' $R/stall.jsonl | head -300 > $OUT/stall.jsonl
[ -e $R/stall.jsonl ] && { grep '"ev":"lease' $R/stall.jsonl | head -3; grep '"ev":"trickle"' $R/stall.jsonl | head -3; grep '"ev":"trickle"' $R/stall.jsonl | tail -3; } > $OUT/stall-lease-trickle-sample.jsonl
[ -e $R/nocred.jsonl ] && cp $R/nocred.jsonl $OUT/
for f in stall.err nocred.err probe.err; do [ -e $R/$f ] && head -15 $R/$f | cut -c1-300 > $OUT/$f-head.txt; done
L=$(ls $R/logs/hadoop-*-datanode-*.log 2>/dev/null)
[ -n "$L" ] && grep -n -m3 -B3 -A16 'OutOfMemoryError' $L | cut -c1-300 > $OUT/datanode-first-ooms.txt
[ -n "$L" ] && grep -n -E 'Login successful|Failed to read expected SASL|Block token verification failed|DataXceiver error processing unknown|Incorrect value for packet|SocketTimeoutException: 60000|exceeds the limit of concurrent|Ending block pool|Exiting Datanode|DataNode is out of memory|Unexpected exception in block pool' $L | cut -c1-300 | head -40 > $OUT/datanode-markers.txt
[ -n "$L" ] && grep -n -A10 'DataXceiver error processing unknown' $L | head -24 | cut -c1-250 > $OUT/datanode-sasl-step2-errors.txt
[ -n "$L" ] && grep -n 'OutOfMemoryError' $L | cut -c1-200 | head -80 > $OUT/datanode-oom-lines.txt
A=$(ls $R/logs/SecurityAuth-*.audit 2>/dev/null); [ -n "$A" ] && grep 'Auth ' $A | grep -v 'Authorization' | cut -c1-220 > $OUT/nn-securityauth-auth-lines.txt
HA=$R/logs/hdfs-audit.log
[ -e $HA ] && { echo "# counts: ugi cmd allowed"; awk -F'\t' '{split($1,a,"allowed="); print $2, $4, "allowed=" a[2]}' $HA | sort | uniq -c;
  echo "# alice: first 3 and last 3 lines"; grep 'ugi=alice@' $HA | head -3; grep 'ugi=alice@' $HA | tail -3; } | cut -c1-260 > $OUT/nn-hdfs-audit-summary.txt
[ -e $R/gc.log ] && grep -E 'Full GC' $R/gc.log | tail -12 | cut -c1-240 > $OUT/gc-fullgc-tail.txt
[ -e $R/jstat.log ] && { head -2 $R/jstat.log; tail -8 $R/jstat.log; } > $OUT/jstat-excerpt.txt
[ -e $R/probe.log ] && { cut -c1-200 $R/probe.log | awk 'NR%5==1' > $OUT/probe-every5th.txt; grep -v ' OK ' $R/probe.log | cut -c1-250 | head -40 > $OUT/probe-failures.txt; }
[ -e $R/sampler.log ] && awk 'NR%10==1' $R/sampler.log > $OUT/sampler-every10s.txt
[ -e $R/jmx-dn-end.json ] && grep -E '"(XceiverCount|DataNodeActiveXceiversCount|BytesWritten|PacketsReceived|WriteBlockOpNumOps|DatanodeNetworkErrors|BlockVerificationFailures)"' $R/jmx-dn-end.json > $OUT/jmx-dn-end-excerpt.txt
cp $R/nnlive.log $R/df.log $R/fds.log $OUT/ 2>/dev/null
