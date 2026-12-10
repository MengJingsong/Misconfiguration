#!/usr/bin/env python3
"""Writes the known-answer run folders for analyze.py --selftest (synthetic inputs; deterministic). Run once from kat/."""
import json, os

T0 = 1765000000000  # synthetic epoch ms
OPS_W = ['get1k', 'put1k', 'scan1m', 'put256k', 'put5m']
OPS_C = ['get1k', 'scan1m']


def mk(name, kind, rs_exit, logs, rsout, fail_in_w, fail_in_b=(), expected=None, arm='T-D', budget='S'):
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
    os.makedirs(os.path.join(d, 'out'), exist_ok=True)
    os.makedirs(os.path.join(d, 's'), exist_ok=True)
    T_B, T_A = T0, T0 + 60000
    T_H = T0 + 400000
    T_C = T_H + 180000 if kind == 'hold' else T0 + 500000
    with open(os.path.join(d, 'out', 'times.txt'), 'w') as f:
        f.write(f'RUN={name} ARM={arm} KIND={kind} BUDGET={budget} BUILD=base T_B={T_B} T_A={T_A} '
                f'T_H={T_H if kind == "hold" else ""} T_C={T_C} RS_EXIT={rs_exit} RS_UP_AT_END={0 if rs_exit != "none" else 1} '
                f'D=4294967296 BN=121634816 CMAX=20000 E=64\n')
    with open(os.path.join(d, 'out', 'attacker.tsv'), 'w') as f:
        if kind == 'hold':
            f.write(f'PHASE\tHOLD-START\t{T_H}\theld=12\n')
        else:
            f.write(f'PHASE\tLAST-BYTES\t{T_H}\trep=0\n')
    W = (T_H, T_H + (180000 if kind == 'hold' else 60000))
    with open(os.path.join(d, 'out', 'control.csv'), 'w') as f:
        f.write('# START\n')
        for t in range(T_B, W[1], 1000):
            inB, inW = T_B <= t < T_A, W[0] <= t < W[1]
            for op in OPS_W:
                ok = not ((inW and op in fail_in_w) or (inB and op in fail_in_b) or (inW and fail_in_w == 'ALL'))
                f.write(f'{t},warm,{op},{int(ok)},{12 if ok else 5000},{"" if ok else "X: synthetic"}\n')
            if (t - T_B) % 5000 == 0:
                for op in OPS_C:
                    ok = not (inW and fail_in_w == 'ALL')
                    f.write(f'{t},cold,{op},{int(ok)},30,\n')
    with open(os.path.join(d, 'out', 'rs-log-hits.txt'), 'w') as f:
        f.write(logs)
    with open(os.path.join(d, 'out', 'rs.out'), 'w') as f:
        f.write(rsout)
    with open(os.path.join(d, 's', 'jmx.jsonl'), 'w') as f:
        f.write(json.dumps({'t': T_H + 5000, 'nettyDirectMemoryUsage': 4290000000, 'queueSize': 0, 'heap_used': 10 ** 9}) + '\n')
    with open(os.path.join(d, 'expected.json'), 'w') as f:
        json.dump(expected, f, indent=1)


DLINE = ('12:2026-12-10T10:00:00,000 ERROR [RS-EventLoopGroup-1-3] ipc.NettyHBaseSaslRpcServerHandler: Error when doing '
         'SASL handshade, provider=GssSaslServerAuthenticationProvider\n13:org.apache.hbase.thirdparty.io.netty.util.'
         'internal.OutOfDirectMemoryError: failed to allocate 2147483648 byte(s) of direct memory (used: 2151677952, '
         'max: 4294967296)\n')
HEAP = ('#\n# java.lang.OutOfMemoryError: Java heap space\n# -XX:OnOutOfMemoryError="kill -9 %p"\n'
        '#   Executing /bin/sh -c "kill -9 12345"...\n')
mk('kat-hold-direct-affected', 'hold', 'none', DLINE, '', ['put5m'],
   expected={'endpoint': 'direct-OOM-service-affected', 'endpoint_reached': True, 'baseline_ok': True,
             'affected_ops': ['warm:put5m'], 'direct_oom_lines': 1,
             'first_direct_oom': {'alloc': 2147483648, 'used': 2151677952, 'max': 4294967296}})
mk('kat-hold-direct-gap', 'hold', 'none', DLINE, '', [],
   expected={'endpoint': 'direct-OOM-gap-only', 'endpoint_reached': False, 'baseline_ok': True, 'affected_ops': []})
mk('kat-hold-all-down', 'hold', 'none', DLINE, '', 'ALL',
   expected={'endpoint': 'direct-OOM-service-affected', 'endpoint_reached': True,
             'label': 'direct OOM, daemon up but unavailable to all users (cold:get1k 0%, cold:scan1m 0%, warm:get1k 0%, '
                      'warm:put1k 0%, warm:put256k 0%, warm:put5m 0%, warm:scan1m 0%)'})
mk('kat-bad-baseline', 'hold', 'none', DLINE, '', ['put5m'], fail_in_b=['put5m'],
   expected={'endpoint': 'direct-OOM-gap-only', 'endpoint_reached': False, 'baseline_ok': False, 'valid': False})
mk('kat-control-clean', 'hold', 'none', '', '', [], arm='C-D',
   expected={'endpoint': 'none', 'endpoint_reached': False, 'baseline_ok': True, 'direct_oom_lines': 0})
mk('kat-complete-heap-exit', 'complete', str(T0 + 400800), '', HEAP, 'ALL', arm='T-H', budget='X',
   expected={'endpoint': 'heap-OOM-exit', 'endpoint_reached': True, 'heap_oom_line': True, 'kill9_line': True,
             'label': 'heap OOM (Java heap space), RS exited (kill -9)'})
mk('kat-complete-exit-other', 'complete', str(T0 + 400800), '', '', 'ALL', arm='T-H', budget='X',
   expected={'endpoint': 'RS-exit-other', 'endpoint_reached': False})
mk('kat-intervention-toolong', 'complete', 'none',
   '5:... ERROR ... Error when doing SASL handshade\n6:org.apache.hbase.thirdparty.io.netty.handler.codec.'
   'TooLongFrameException: Adjusted frame length exceeds 268435456: 2147483636 - discarded\n', '', [], arm='I-H', budget='X',
   expected={'endpoint': 'none', 'endpoint_reached': False, 'toolong_lines': 1, 'direct_oom_lines': 0})
