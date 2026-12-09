#!/usr/bin/env bash
# Copies the harness from the work folder on pc63 to the node's run folder (the node has no NFS home).
set -euo pipefail
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
rsync -a --delete /users/jason92/writeup-hbase/s4/o59/harness/ pc89:$RUN/harness/
