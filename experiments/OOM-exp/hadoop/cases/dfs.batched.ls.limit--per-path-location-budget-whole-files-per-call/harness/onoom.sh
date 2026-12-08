#!/bin/bash
# S1 amendment A2: run by the NameNode JVM on its first OutOfMemoryError (-XX:OnOutOfMemoryError=<this script>). HotSpot
# forks this command from the thread that threw and waits for it there (os::fork_and_exec -> waitpid), so that thread is
# the one in wchan do_wait. Records the epoch ms and its tid/nid into <run>/oom-first.txt (the run dir is read from the
# JVM's -Xloggc path); the nid is matched to a thread name in the run's thread dumps afterwards.
P=$PPID
while [ "${P:-1}" -gt 1 ] && [ "$(cat /proc/$P/comm 2>/dev/null)" != java ]; do P=$(awk '{print $4}' /proc/$P/stat); done
R=$(tr '\0' '\n' < /proc/$P/cmdline | grep -- '^-Xloggc:' | sed 's/^-Xloggc://; s#/gc.log$##')
{ echo "epoch_ms $(date +%s%3N) jvm $P"
  for t in /proc/$P/task/*; do
    w=$(cat $t/wchan 2>/dev/null)
    [ "$w" = do_wait ] && echo "thrower_tid $(basename $t) nid 0x$(printf %x $(basename $t)) wchan $w"
  done
} > ${R:-/tmp}/oom-first.txt 2>&1
exit 0
