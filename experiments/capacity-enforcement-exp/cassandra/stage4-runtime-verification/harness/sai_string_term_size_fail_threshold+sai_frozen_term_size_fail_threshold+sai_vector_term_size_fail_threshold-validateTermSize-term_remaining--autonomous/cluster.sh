#!/bin/bash
# Cluster-tier driver, order 205 run 1 (B3a-B3e + amendments A4-A6). Usage: cluster.sh gen | C1C4 | C2C3 | C5 | C6
set -u
B=/mydata/jingsong-cass-s4/o205-r2
C=$B/c509
R=$B/s4run
L=$B/cluster-logs
RUN=$1
mkdir -p $L
exec > >(tee -a $L/cluster-$RUN.log) 2>&1
set -x
date -Is
cd $C 2>/dev/null || { cp -a /mydata/s4/cassandra-base $C && cd $C; }
test -f conf/cassandra.yaml.orig || cp conf/cassandra.yaml conf/cassandra.yaml.orig

ms() { date +%s%3N; }
cq() { bin/cqlsh --request-timeout=120 "$@"; }
mx() { bin/nodetool sjk mx -b "$1" -mg -f Value 2>&1 | grep -v '^$' | tail -1; }
sai_mx() { mx "org.apache.cassandra.metrics:type=StorageAttachedIndex,keyspace=ks,table=$1,index=$2,scope=IndexMetrics,name=MemtableIndexBytes"; }
tbl_mx() { mx "org.apache.cassandra.metrics:type=Table,keyspace=ks,scope=$1,name=MemtableOnHeapDataSize"; }
heapB() { local p=$(cat $R/cassandra.pid); jcmd $p GC.run >/dev/null; jmap -histo:live $p | awk '$4=="[B"{print $3}'; }
rows() { cq -e "$1" 2>&1 | grep -o '([0-9]* rows)'; }
probe_big() { rows "SELECT k FROM ks.t_big WHERE v = '$(cat $R/gen/probe.txt)'"; }
probe_frz() { rows "SELECT k FROM ks.t_frz WHERE v = $(cat $R/gen/probe_frz.txt)"; }
ann() { rows "SELECT k FROM ks.t_vec ORDER BY v ANN OF [$(head -1 $R/gen/vec1.cql | sed 's/.*\[//; s/\].*//')] LIMIT 5"; }
refusals() { grep -c 'too large and cannot be indexed' $C/logs/system.log; }
idxdisk() { du -cb $R/data/ks/$1-*/*$2* 2>/dev/null | tail -1; }
datadisk() { du -cb $R/data/ks/$1-*/*-Data.db 2>/dev/null | tail -1; }
saiview() { cq -e "SELECT index_name, sstable_name, per_column_disk_size FROM system_views.sai_sstable_indexes WHERE keyspace_name='ks'" 2>&1 | grep -E 'idx_|rows'; }
ndatadb() { find $R/data/ks -name '*-Data.db' | wc -l; }

mkyaml() { # $1 string fail, $2 frozen fail, $3 vector fail
  cp conf/cassandra.yaml.orig conf/cassandra.yaml
  cat >> conf/cassandra.yaml <<Y
# --- order 205 stage-4 run 1 ---
data_file_directories:
    - $R/data
commitlog_directory: $R/commitlog
saved_caches_directory: $R/saved_caches
hints_directory: $R/hints
cdc_raw_directory: $R/cdc
memtable_heap_space: 1024MiB
sai_string_term_size_warn_threshold: 1KiB
sai_string_term_size_fail_threshold: $1
sai_frozen_term_size_warn_threshold: 1KiB
sai_frozen_term_size_fail_threshold: $2
sai_vector_term_size_warn_threshold: 1KiB
sai_vector_term_size_fail_threshold: $3
Y
  grep -nE '^(data_file_directories|commitlog_directory|memtable_heap_space|memtable_allocation_type|authenticator|sai_.*term_size)' conf/cassandra.yaml
}
start() {
  ps -eo cmd | grep -q '[C]assandraDaemon' && { echo STOP a CassandraDaemon already runs; exit 1; }
  rm -rf $R/data $R/commitlog $R/saved_caches $R/hints $R/cdc $C/logs; mkdir -p $R
  MAX_HEAP_SIZE=3G HEAP_NEWSIZE=400M systemd-run --user --scope -p MemorySwapMax=0 bin/cassandra -p $R/cassandra.pid > $R/stdout.log 2>&1
  for i in $(seq 1 90); do
    sleep 4
    ps -eo cmd | grep -q '[C]assandraDaemon' || { echo STOP daemon died; tail -20 $R/stdout.log; exit 1; }
    bin/nodetool status 2>/dev/null | grep -q '^UN' && bin/nodetool statusbinary 2>/dev/null | grep -q running && break
  done
  bin/nodetool status | grep '^UN' || { echo STOP not UN; exit 1; }
  grep -E 'Xmx|Xms' $R/stdout.log | head -1 | tr ' ' '\n' | grep -E 'Xm[xs]|Xmn'
}
stop() {
  bin/nodetool stopdaemon
  for i in $(seq 1 30); do ps -eo cmd | grep -q '[C]assandraDaemon' || break; sleep 2; done
  ps -eo cmd | grep -q '[C]assandraDaemon' && kill $(cat $R/cassandra.pid)
  sleep 3; ps -eo cmd | grep '[C]assandraDaemon' || echo "no CassandraDaemon left"
  cp $C/logs/system.log $L/$RUN-system.log
}
schema() {
  cq -e "CREATE KEYSPACE ks WITH replication = {'class':'SimpleStrategy','replication_factor':1};
CREATE TABLE ks.t_big (k int PRIMARY KEY, v text); CREATE INDEX idx_big ON ks.t_big(v) USING 'sai';
CREATE TABLE ks.t_small (k int PRIMARY KEY, v text); CREATE INDEX idx_small ON ks.t_small(v) USING 'sai';
CREATE TABLE ks.t_frz (k int PRIMARY KEY, v frozen<list<text>>); CREATE INDEX idx_frz ON ks.t_frz(FULL(v)) USING 'sai';
CREATE TABLE ks.t_vec (k int PRIMARY KEY, v vector<float, 2304>); CREATE INDEX idx_vec ON ks.t_vec(v) USING 'sai';"
  cq -e "DESCRIBE TABLES" -k ks
}
read_str() { # $1 stage label
  echo "== READ $1 t=$(ms)"
  echo "R $1 sstables_Data.db=$(ndatadb)"
  echo "R $1 mtIdxBytes idx_big=$(sai_mx t_big idx_big) idx_small=$(sai_mx t_small idx_small) idx_frz=$(sai_mx t_frz idx_frz)"
  echo "R $1 MemtableOnHeapDataSize t_big=$(tbl_mx t_big) t_frz=$(tbl_mx t_frz) t_small=$(tbl_mx t_small)"
  echo "R $1 heap_[B_live=$(heapB)"
  echo "R $1 probe_big=$(probe_big) probe_frz=$(probe_frz)"
  echo "R $1 refusal_log_lines=$(refusals)"
}
read_disk() {
  echo "== DISK $1 t=$(ms)"
  echo "R $1 du idx_big=$(idxdisk t_big idx_big) idx_small=$(idxdisk t_small idx_small) idx_frz=$(idxdisk t_frz idx_frz)"
  echo "R $1 Data.db t_big=$(datadisk t_big) t_frz=$(datadisk t_frz) t_small=$(datadisk t_small)"
  saiview | sed "s/^/R $1 view /"
  echo "R $1 probe_big=$(probe_big) probe_frz=$(probe_frz)"
}
load_str() {
  for t in small big frz; do
    s=$(ms); cq -e "COPY ks.t_$t (k,v) FROM '$R/gen/$t.csv' WITH MAXBATCHSIZE=1 AND CHUNKSIZE=50" 2>&1 | grep -v '^Processed' | tail -4; echo "load t_$t ms=$(( $(ms)-s ))"
  done
  cq -e "SELECT count(*) FROM ks.t_big; SELECT count(*) FROM ks.t_frz; SELECT count(*) FROM ks.t_small;" 2>&1 | grep -A2 count | grep -E '^ *[0-9]' | tee $R/counts.txt
  [ "$(grep -c '^ *2000$' $R/counts.txt)" = 3 ] || { echo "STOP a table did not load 2000 rows"; stop; exit 1; }
}
flip_rebuild() { # $1 fail value, $2 label
  bin/nodetool setguardrailsconfig sai_string_term_size_threshold $1 1KiB
  bin/nodetool setguardrailsconfig sai_frozen_term_size_threshold $1 1KiB
  bin/nodetool getguardrailsconfig | grep -i term_size
  s=$(ms); bin/nodetool rebuild_index ks t_big idx_big; bin/nodetool rebuild_index ks t_frz idx_frz; echo "rebuild ms=$(( $(ms)-s ))"
  for i in $(seq 1 60); do bin/nodetool compactionstats | grep -Eq 'pending tasks:? +0' && break; sleep 5; done
  bin/nodetool compactionstats | head -3
  read_disk $2
  echo "R $2 refusal_log_lines=$(refusals)"
}

case $RUN in
gen)
  mkdir -p $R/gen && cd $R/gen
  python3 -I - <<'P'
import random, csv
r = random.Random(42)
def s(n): return ''.join(chr(97 + r.randrange(26)) for _ in range(n))
with open('big.csv','w',newline='') as f:
    w = csv.writer(f)
    for k in range(2000):
        v = s(12288); w.writerow([k, v])
        if k == 0: open('probe.txt','w').write(v)
with open('small.csv','w',newline='') as f:
    w = csv.writer(f)
    for k in range(2000): w.writerow([k, s(1024)])
for p in (1, 2):
    with open(f'vec{p}.cql','w') as f:
        for k in range(500):
            v = ','.join('%.4f' % (0.01 + r.random()) for _ in range(2304))
            f.write(f'INSERT INTO ks.t_vec (k, v) VALUES ({k}, [{v}]);\n')
r = random.Random(43)
with open('frz.csv','w',newline='') as f:
    w = csv.writer(f)
    for k in range(2000):
        lit = '[' + ','.join("'%s'" % s(4096) for _ in range(3)) + ']'
        w.writerow([k, lit])
        if k == 0: open('probe_frz.txt','w').write(lit)
P
  ls -l $R/gen; wc -c $R/gen/probe.txt $R/gen/probe_frz.txt;;
C1C4)
  mkyaml 8KiB 8KiB 32KiB; start; bin/nodetool getguardrailsconfig | grep -i term_size; schema; load_str
  read_str C1-load
  bin/nodetool flush ks; sleep 5; read_disk C1-flush
  flip_rebuild 16KiB C4-rebuild
  stop;;
C2C3)
  mkyaml 16KiB 16KiB 32KiB; start; bin/nodetool getguardrailsconfig | grep -i term_size; schema; load_str
  read_str C2-load
  bin/nodetool flush ks; sleep 5; read_disk C2-flush
  flip_rebuild 8KiB C3-rebuild
  stop;;
C5|C6)
  if [ $RUN = C5 ]; then mkyaml 8KiB 8KiB 8KiB; else mkyaml 8KiB 8KiB 32KiB; fi
  start; bin/nodetool getguardrailsconfig | grep -i term_size; schema
  s=$(ms); cq -f $R/gen/vec1.cql > $L/$RUN-vec1.out 2>&1; echo "vec1 ms=$(( $(ms)-s )) errors=$(grep -ci error $L/$RUN-vec1.out)"
  cq -e "SELECT count(*) FROM ks.t_vec" | grep -E '^ *[0-9]'
  echo "R $RUN-vec1 sstables_Data.db=$(ndatadb) mtIdxBytes idx_vec=$(sai_mx t_vec idx_vec) MemtableOnHeapDataSize t_vec=$(tbl_mx t_vec) heap_[B_live=$(heapB) ann=$(ann) refusal_log_lines=$(refusals)"
  if [ $RUN = C5 ]; then
    s=$(ms); cq -f $R/gen/vec2.cql > $L/$RUN-vec2.out 2>&1; echo "vec2 ms=$(( $(ms)-s )) errors=$(grep -ci error $L/$RUN-vec2.out)"
    echo "R $RUN-vec2 sstables_Data.db=$(ndatadb) mtIdxBytes idx_vec=$(sai_mx t_vec idx_vec) MemtableOnHeapDataSize t_vec=$(tbl_mx t_vec) heap_[B_live=$(heapB) ann=$(ann) refusal_log_lines=$(refusals)"
  fi
  bin/nodetool flush ks; sleep 5
  echo "R $RUN-flush du idx_vec=$(idxdisk t_vec idx_vec) Data.db t_vec=$(datadisk t_vec) ann=$(ann)"; saiview | sed "s/^/R $RUN-flush view /"
  if [ $RUN = C5 ]; then
    s=$(ms); bin/nodetool rebuild_index ks t_vec idx_vec; echo "rebuild ms=$(( $(ms)-s ))"
    for i in $(seq 1 60); do bin/nodetool compactionstats | grep -Eq 'pending tasks:? +0' && break; sleep 5; done
    echo "R $RUN-rebuild du idx_vec=$(idxdisk t_vec idx_vec) ann=$(ann) refusal_log_lines=$(refusals)"; saiview | sed "s/^/R $RUN-rebuild view /"
  fi
  stop;;
esac
date -Is; echo "CLUSTER-$RUN-DONE"
