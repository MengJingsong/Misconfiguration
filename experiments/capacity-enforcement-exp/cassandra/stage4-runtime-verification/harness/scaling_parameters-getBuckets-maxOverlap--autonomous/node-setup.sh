#!/bin/bash
# B3a configuration (amended AM1). Edits conf/cassandra.yaml in the run copy only.
set -eux
W=/mydata/jingsong-cass-s4/o236; C=$W/cassandra; N=$W/node; Y=$C/conf/cassandra.yaml
mkdir -p $N/{data,commitlog,saved_caches,hints,cdc_raw,logs}
cp -n $Y $Y.orig
python3 - "$Y" "$N" <<'PY'
import re,sys
y,n=sys.argv[1],sys.argv[2]; s=open(y).read()
def sub(pat,rep):
    global s
    s2,k=re.subn(pat,rep,s,flags=re.M)
    assert k>=1,pat; s=s2
sub(r'^# data_file_directories:\n#     - /var/lib/cassandra/data', f'data_file_directories:\n    - {n}/data')
sub(r'^# commitlog_directory:.*$', f'commitlog_directory: {n}/commitlog')
sub(r'^# saved_caches_directory:.*$', f'saved_caches_directory: {n}/saved_caches')
sub(r'^# hints_directory:.*$', f'hints_directory: {n}/hints')
sub(r'^# cdc_raw_directory:.*$', f'cdc_raw_directory: {n}/cdc_raw')
sub(r'^auto_snapshot: true', 'auto_snapshot: false')
sub(r'^# ?concurrent_compactors:.*$', 'concurrent_compactors: 2')
sub(r'^compaction_throughput: .*$', 'compaction_throughput: 0MiB/s')
sub(r'^listen_address: localhost', 'listen_address: 127.0.0.1')
sub(r'^rpc_address: localhost', 'rpc_address: 127.0.0.1')
open(y,'w').write(s)
PY
diff $Y.orig $Y || true
grep -n 'seeds:' $Y
