#!/usr/bin/env python3
# o145 B3a config edit (amendment A-2): replace uncommented keys in place, add commented-only keys once, edit the seeds line.
# Usage: edit_yaml.py <cassandra.yaml> <W> <row_cache_size_MiB>
import re, sys, yaml
path, W, C = sys.argv[1], sys.argv[2], sys.argv[3]
N = W + '/node'
want = {
 'cluster_name': 'o145', 'listen_address': '127.0.0.1', 'rpc_address': '127.0.0.1',
 'storage_port': '17145', 'native_transport_port': '19145',
 'data_file_directories': '[%s/data]' % N, 'commitlog_directory': N + '/commitlog',
 'hints_directory': N + '/hints', 'saved_caches_directory': N + '/saved_caches', 'cdc_raw_directory': N + '/cdc',
 'row_cache_class_name': 'org.apache.cassandra.cache.SerializingCacheProvider',
 'row_cache_size': '%sMiB' % C, 'row_cache_save_period': '0s', 'file_cache_size': '32MiB', 'disk_access_mode': 'standard',
}
lines = open(path).read().split('\n')
done = set()
for i, l in enumerate(lines):
    m = re.match(r'^([a-z_]+):', l)
    if m and m.group(1) in want:
        lines[i] = '%s: %s' % (m.group(1), want[m.group(1)]); done.add(m.group(1))
    if re.match(r'^\s*- seeds:', l):
        lines[i] = re.sub(r'- seeds:.*', '- seeds: "127.0.0.1:17145"', l); done.add('seeds')
add = [k for k in want if k not in done]
if add:
    lines += ['', '# o145 stage-4 additions (amendment A-2)'] + ['%s: %s' % (k, want[k]) for k in add]
open(path, 'w').write('\n'.join(lines))
y = yaml.safe_load(open(path))
exp = {'cluster_name': 'o145', 'listen_address': '127.0.0.1', 'rpc_address': '127.0.0.1', 'storage_port': 17145,
       'native_transport_port': 19145, 'data_file_directories': [N + '/data'], 'commitlog_directory': N + '/commitlog',
       'hints_directory': N + '/hints', 'saved_caches_directory': N + '/saved_caches', 'cdc_raw_directory': N + '/cdc',
       'row_cache_class_name': 'org.apache.cassandra.cache.SerializingCacheProvider', 'row_cache_size': '%sMiB' % C,
       'row_cache_save_period': '0s', 'file_cache_size': '32MiB', 'disk_access_mode': 'standard'}
bad = {k: (y.get(k), v) for k, v in exp.items() if y.get(k) != v}
seeds = y['seed_provider'][0]['parameters'][0]['seeds']
print('YAML added=%s seeds=%s bad=%s' % (add, seeds, bad))
sys.exit(1 if bad or seeds != '127.0.0.1:17145' else 0)
