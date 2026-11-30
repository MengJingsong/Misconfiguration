#!/usr/bin/env python3
"""B3a yaml (S4-A1 paths): remove the listed top-level keys (with their indented/continued lines) from the pristine
cassandra.yaml and append this run's block. Usage: yamledit.py <pristine.yaml> <out.yaml> <S4> <L|default> <G>"""
import sys, re
src, dst, S4, L, G = sys.argv[1:6]
R = S4 + "/run"
block = {
 'cluster_name': 's4crl',
 'data_file_directories': f'[{R}/data]',
 'commitlog_directory': f'{R}/commitlog',
 'saved_caches_directory': f'{R}/saved_caches',
 'hints_directory': f'{R}/hints',
 'cdc_raw_directory': f'{R}/cdc',
 'listen_address': '127.0.0.1',
 'rpc_address': '127.0.0.1',
 'storage_port': '17000',
 'native_transport_port': '19042',
 'seed_provider': '[{class_name: org.apache.cassandra.locator.SimpleSeedProvider, parameters: [{seeds: "127.0.0.1:17000"}]}]',
 'native_transport_max_threads': '1',
 'native_transport_timeout': '120s',
 'native_transport_max_request_data_in_flight_per_ip': L,
 'native_transport_max_request_data_in_flight': G,
}
keys = set(block) | {'native_transport_max_concurrent_requests_in_bytes_per_ip', 'native_transport_max_concurrent_requests_in_bytes'}
out, skip = [], False
for line in open(src):
    m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*:', line)
    if m:
        skip = m.group(1) in keys
    elif skip and line.strip() and not line.startswith((' ', '\t', '-', '#')):
        skip = False
    if skip and (line.startswith((' ', '\t', '-')) or m):
        continue
    out.append(line)
out.append('\n# ---- stage-4 o70 (B3a, S4-A1) ----\n')
for k, v in block.items():
    if k == 'native_transport_max_request_data_in_flight_per_ip' and v == 'default':
        out.append(f'# {k}: unset (default maxMemory/40, S4-A5)\n')
        continue
    out.append(f'{k}: {v}\n')
open(dst, 'w').writelines(out)
