#!/bin/bash
# run 2, cluster tier helper: one stage per call. Usage: cl.sh gen | C1 | C2 | C5 | C6  [tag]
# B3a (A4), B3b, B3c (A5, D2), B3d (+ vector real heap via jcmd), B3e. Written by the run-2 session.
B=/mydata/jingsong-cass-s4/o205-run2; C=$B/c509; R=$B/s4run; L=$B/logs; G=$B/gen
RUN=$1; TAG=${2:-$1}
exec > $L/cl-$TAG.log 2>&1
date -Is
test -d $C || cp -a /mydata/s4/cassandra-base $C
cd $C; test -f conf/cassandra.yaml.orig || cp conf/cassandra.yaml conf/cassandra.yaml.orig
NT="timeout 300 bin/nodetool"
cq() { timeout 600 bin/cqlsh --request-timeout=120 "$@"; }
pid() { cat $R/cassandra.pid; }
mx() { $NT sjk mx -b "$1" -mg -f Value 2>&1 | grep -v '^$' | tail -1; }
saimx() { mx "org.apache.cassandra.metrics:type=StorageAttachedIndex,keyspace=ks,table=$1,index=$2,scope=IndexMetrics,name=MemtableIndexBytes"; }
tblmx() { mx "org.apache.cassandra.metrics:type=Table,keyspace=ks,scope=$1,name=MemtableOnHeapDataSize"; }
histo() { timeout 300 jcmd $(pid) GC.class_histogram > $L/histo-$TAG-$1.txt; awk '$4=="[B"{b=$3} $4=="[F"{f=$3} END{print "[B=" b, "[F=" f}' $L/histo-$TAG-$1.txt; timeout 120 jcmd $(pid) GC.heap_info | grep -m1 -iE 'used' | sed 's/^ */heap_info: /'; }
rows() { cq -e "$1" 2>&1 | grep -oE '\([0-9]+ rows\)|Error.*' | head -1; }
pbig() { rows "SELECT k FROM ks.t_big WHERE v = '$(cat $G/probe.txt)'"; }
pfrz() { rows "SELECT k FROM ks.t_frz WHERE v = $(cat $G/probe_frz.txt)"; }
ann() { rows "SELECT k FROM ks.t_vec ORDER BY v ANN OF [$(head -1 $G/vec1.cql | sed 's/.*\[//; s/\].*//')] LIMIT 5"; }
refl() { grep -c 'too large and cannot be indexed' $C/logs/system.log; }
du1() { du -cb $R/data/ks/$1-*/*$2* 2>/dev/null | tail -1 | cut -f1; }
ddb() { du -cb $R/data/ks/$1-*/*-Data.db 2>/dev/null | tail -1 | cut -f1; }
ndb() { find $R/data/ks -name '*-Data.db' 2>/dev/null | wc -l; }
view() { cq -e "SELECT index_name, sstable_name, per_column_disk_size FROM system_views.sai_sstable_indexes WHERE keyspace_name='ks'" 2>&1 | grep -E 'idx_|rows' | sed "s/^/V $1 /"; }
waitcomp() { for i in $(seq 1 120); do $NT compactionstats 2>&1 | grep -Eiq 'pending tasks[: ]+0\b' && return 0; sleep 5; done; echo "compactionstats wait TIMED OUT"; }
yaml() { cp conf/cassandra.yaml.orig conf/cassandra.yaml; cat >> conf/cassandra.yaml <<Y
# --- order 205 stage-4 run 2 ---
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
grep -E '^(authenticator|memtable_allocation_type|memtable_heap_space)' conf/cassandra.yaml; }
start() {
  ps -eo cmd | grep -q '[C]assandraDaemon' && { echo "STOP daemon already running"; exit 1; }
  rm -rf $R $C/logs; mkdir -p $R
  MAX_HEAP_SIZE=3G HEAP_NEWSIZE=400M systemd-run --user --scope -q -p MemorySwapMax=0 bin/cassandra -p $R/cassandra.pid > $R/stdout.log 2>&1
  for i in $(seq 1 75); do sleep 4
    ss -ltn | grep -q ':9042 ' && $NT status 2>/dev/null | grep -q '^UN' && break
  done
  ss -ltn | grep -q ':9042 ' || { echo "STOP native port not open"; tail $R/stdout.log; stop; exit 1; }
  echo "started pid $(pid) after ~$((i*4)) s"; ps -o args= -p $(pid) | tr ' ' '\n' | grep -E '^-Xm[xsn]'
  cat /proc/$(pid)/cgroup | tail -1; cat /sys/fs/cgroup$(cut -d: -f3 /proc/$(pid)/cgroup | tail -1)/memory.swap.max 2>/dev/null | sed 's/^/swap.max=/'
  $NT getguardrailsconfig 2>&1 | grep -i term_size
}
stop() {
  p=$(pid); $NT stopdaemon >/dev/null 2>&1
  for i in $(seq 1 30); do kill -0 $p 2>/dev/null || break; sleep 2; done
  kill -0 $p 2>/dev/null && { kill $p; sleep 10; kill -9 $p 2>/dev/null; }
  ps -eo cmd | grep '[C]assandraDaemon' || echo "no CassandraDaemon left"
  cp $C/logs/system.log $L/system-$TAG.log 2>/dev/null
}
schema() { cq -e "CREATE KEYSPACE ks WITH replication = {'class':'SimpleStrategy','replication_factor':1};
CREATE TABLE ks.t_big (k int PRIMARY KEY, v text); CREATE INDEX idx_big ON ks.t_big(v) USING 'sai';
CREATE TABLE ks.t_small (k int PRIMARY KEY, v text); CREATE INDEX idx_small ON ks.t_small(v) USING 'sai';
CREATE TABLE ks.t_frz (k int PRIMARY KEY, v frozen<list<text>>); CREATE INDEX idx_frz ON ks.t_frz(FULL(v)) USING 'sai';
CREATE TABLE ks.t_vec (k int PRIMARY KEY, v vector<float, 2304>); CREATE INDEX idx_vec ON ks.t_vec(v) USING 'sai';"; echo "schema rc=$?"; }
rstr() { echo "R $1 ndatadb=$(ndb) mib idx_big=$(saimx t_big idx_big) idx_small=$(saimx t_small idx_small) idx_frz=$(saimx t_frz idx_frz)"
  echo "R $1 mtOnHeap t_big=$(tblmx t_big) t_frz=$(tblmx t_frz) t_small=$(tblmx t_small)"
  echo "R $1 histo $(histo $1 | tr '\n' ' ')"; echo "R $1 probe_big=$(pbig) probe_frz=$(pfrz) refusal_lines=$(refl)"; }
rdisk() { echo "R $1 du idx_big=$(du1 t_big idx_big) idx_small=$(du1 t_small idx_small) idx_frz=$(du1 t_frz idx_frz)"
  echo "R $1 Data.db t_big=$(ddb t_big) t_small=$(ddb t_small) t_frz=$(ddb t_frz)"; view $1; echo "R $1 probe_big=$(pbig) probe_frz=$(pfrz) refusal_lines=$(refl)"; }
flip() { $NT setguardrailsconfig sai_string_term_size_threshold $1 1KiB; $NT setguardrailsconfig sai_frozen_term_size_threshold $1 1KiB
  $NT getguardrailsconfig | grep -iE 'sai_(string|frozen)_term_size'
  $NT rebuild_index ks t_big idx_big; echo "rebuild big rc=$?"; $NT rebuild_index ks t_frz idx_frz; echo "rebuild frz rc=$?"; waitcomp; }
load() { for t in small big frz; do s=$(date +%s); cq -e "COPY ks.t_$t (k,v) FROM '$G/$t.csv' WITH MAXBATCHSIZE=1 AND CHUNKSIZE=50" 2>&1 | grep -vE '^Processed|^$' | tail -3; echo "load t_$t s=$(( $(date +%s)-s ))"; done
  for t in big small frz; do echo "count t_$t $(cq -e "SELECT count(*) FROM ks.t_$t" 2>&1 | grep -E '^ *[0-9]+ *$' | tr -d ' ')"; done; }
case $RUN in
gen) mkdir -p $G && cd $G && python3 -I - <<'P'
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
  ls -l $G; sha256sum $G/*;;
C1|C2)
  if [ $RUN = C1 ]; then yaml 8KiB 8KiB 32KiB; FL=16KiB; else yaml 16KiB 16KiB 32KiB; FL=8KiB; fi
  start; schema; echo "R $TAG-empty histo $(histo empty | tr '\n' ' ')"; load
  rstr $TAG-load
  $NT flush ks; sleep 5; waitcomp; rdisk $TAG-flush
  flip $FL; rdisk $TAG-rebuild$FL
  stop;;
C5|C6)
  if [ $RUN = C5 ]; then yaml 8KiB 8KiB 8KiB; else yaml 8KiB 8KiB 32KiB; fi
  start; schema; echo "R $TAG-empty histo $(histo empty | tr '\n' ' ')"
  for p in ${VECS:-1 2}; do
    s=$(date +%s); cq -f $G/vec$p.cql > $L/$TAG-vec$p.out 2>&1; echo "vec$p s=$(( $(date +%s)-s )) errlines=$(grep -ci error $L/$TAG-vec$p.out)"
    echo "count t_vec $(cq -e 'SELECT count(*) FROM ks.t_vec' 2>&1 | grep -E '^ *[0-9]+ *$' | tr -d ' ')"
    echo "R $TAG-vec$p ndatadb=$(ndb) mib idx_vec=$(saimx t_vec idx_vec) mtOnHeap t_vec=$(tblmx t_vec) ann=$(ann) refusal_lines=$(refl)"
    echo "R $TAG-vec$p histo $(histo vec$p | tr '\n' ' ')"
  done
  $NT flush ks; sleep 5; waitcomp
  echo "R $TAG-flush du idx_vec=$(du1 t_vec idx_vec) Data.db t_vec=$(ddb t_vec) ann=$(ann)"; view $TAG-flush
  echo "R $TAG-flush histo $(histo flush | tr '\n' ' ')"
  $NT rebuild_index ks t_vec idx_vec; echo "rebuild rc=$?"; waitcomp
  echo "R $TAG-rebuild du idx_vec=$(du1 t_vec idx_vec) ann=$(ann) refusal_lines=$(refl)"; view $TAG-rebuild
  stop;;
esac
du -sh $R; df -h /mydata | tail -1; date -Is; echo "CL-$TAG-DONE"
