#!/bin/bash
# U11: copy small excerpts of each run folder (on the node) into <dest>/<run>/; usage: collect.sh <dest> <run dir>...
DEST=$1; shift
for R in "$@"; do
  r=$(basename $R); O=$DEST/$r; mkdir -p $O
  for f in run.log vmflags.txt getconf.txt env.txt cmdline.txt conf-diff.txt rm1.exit rm2.exit deleted-dumps.txt deleted-logs.txt list.log metrics-end.json; do
    [ -e $R/$f ] && cut -c1-400 $R/$f > $O/$f; done
  [ -e $R/driver.log ] && { head -4 $R/driver.log; echo ...; tail -8 $R/driver.log; grep -E '^(REPORT|KILLFAIL|UNREGFAIL|STOP)' $R/driver.log; } | cut -c1-300 > $O/driver-head-tail.txt
  [ -e $R/driver.err ] && grep -v -E 'WARN|INFO|^\s+at ' $R/driver.err | cut -c1-300 | head -20 > $O/driver-err.txt
  [ -e $R/list.err ] && grep -v -E 'WARN|INFO' $R/list.err | cut -c1-300 | head -40 > $O/list-err.txt
  [ -e $R/endpoint.txt ] && cut -c1-400 $R/endpoint.txt | grep -v -E 'GuiceComponentProviderFactory|^INFO: (Registering|Binding|Initiating)|WebApplicationImpl' > $O/endpoint.txt
  [ -e $R/dump-analysis.txt ] && cut -c1-1500 $R/dump-analysis.txt > $O/dump-analysis.txt
  for h in $R/histo-*.txt; do [ -e $h ] && { head -14 $h; grep -E 'rmapp\.(RMAppImpl|attempt\.RMAppAttemptImpl|RMAppFailedAttemptEvent|attempt\.RMAppAttemptEvent)$|BoundedAppender$|^Total' $h; } > $O/$(basename $h .txt)-head.txt; done
  for g in $R/gc-rm*.log; do [ -e $g ] && { grep -E 'Full GC' $g | head -3; echo ...; grep -E 'Full GC' $g | tail -6; tail -12 $g; } | cut -c1-400 > $O/$(basename $g .log)-fullgc.txt; done
  [ -e $R/jstat.log ] && { head -2 $R/jstat.log; echo ...; tail -5 $R/jstat.log; } > $O/jstat-head-tail.txt
  [ -e $R/sampler.log ] && { head -2 $R/sampler.log; echo ...; tail -4 $R/sampler.log; } > $O/sampler-head-tail.txt
  [ -e $R/probe.log ] && { head -4 $R/probe.log; echo ...; grep -E ' ERR ' $R/probe.log | head -10; echo ...; tail -6 $R/probe.log; } > $O/probe-head-tail.txt
  cat $R/excerpt-hadoop-*-resourcemanager-rm1.log*.txt 2>/dev/null | grep -a -E 'FATAL|OutOfMemoryError|Error in dispatcher|bbye|SHUTDOWN_MSG|Halting|max number of completed apps|threw an Error|IPC Server handler.*(Error|Exception)|Jetty|HTTP' | cut -c1-300 | head -60 > $O/rm1-markers.txt
  cat $R/excerpt-hadoop-*-resourcemanager-rm2.log*.txt 2>/dev/null | grep -a -E 'STARTUP_MSG|Transitioned to active|FATAL|OutOfMemoryError|SHUTDOWN_MSG' | cut -c1-300 | head -20 > $O/rm2-markers.txt
  [ -e $R/jstack-end.txt ] && grep -E '^"' $R/jstack-end.txt | cut -c1-160 | head -80 > $O/jstack-threads.txt
  find $O -size 0 -delete
done
