#!/usr/bin/env python3
"""A17 B30 known-answer test for verdict.py (and an independent read-back of the new FH30 / the FMAX frame).
Usage: python3 -I ka_test.py <harness dir>   -> prints one line per check and 'KA PASS n/n' or 'KA FAIL'."""
import json, os, shutil, struct, subprocess, sys, tempfile, zlib

H = sys.argv[1]
FL = '-XX:MaxHeapSize=%d -XX:MaxDirectMemorySize=%d +UseG1GC\n'
OK_FLAGS = FL % (33285996544, 16642998272)
OOME_FI = ('OOME-initiating thread: trace serial 1, thread serial 2\n    at java.lang.OutOfMemoryError.<init>(?:-1)\n'
           '    at org.apache.cassandra.net.ForwardingInfo$1.deserialize(ForwardingInfo.java:103)\n')
OOME_OTHER = OOME_FI.replace('net.ForwardingInfo$1.deserialize(ForwardingInfo.java:103)', 'db.Memtable.put(Memtable.java:1)')
T = 1800000000000

def mk(root, name, endpoint='NONE', probe_ok=True, flags=OK_FLAGS, oome=None, env='END\n', garble=False, empty=False):
    R = os.path.join(root, name); os.makedirs(R)
    if empty: return
    if garble:
        open(os.path.join(R, 'result.txt'), 'w').write('\x00garbage t_send=\nDONE?\n'); return
    res = 'run=%s build=base heap=auto kind=FMAX jfr=0 dump=1 conns=2\nS1=2/2 S2=recv6,proc6,err0,corrupt0\nt_send=%d\n' % (name, T)
    so = 'INFO starting\n-XX:OnOutOfMemoryError=kill -9 %p\n'
    ex = 'exit=143 %d\n' % (T + 99000)
    if endpoint == 'HEAP':
        so += 'java.lang.OutOfMemoryError: Java heap space\nDumping heap to x.hprof\n'
        res += 't_banner=%d banner_dt_ms=7000\nt_send=%d t_death=%d dt_ms=40000\n' % (T + 7000, T, T + 40000); ex = 'exit=137 %d\n' % (T + 40000)
    elif endpoint == 'VM':
        so += 'java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n'
        res += 't_banner=%d banner_dt_ms=3000\nt_send=%d t_death=%d dt_ms=3400\n' % (T + 3000, T, T + 3400); ex = 'exit=137 %d\n' % (T + 3400)
    else:
        res += 't_send=%d alive_60s\n' % T
    res += 'class=x\nDONE\n'
    open(os.path.join(R, 'result.txt'), 'w').write(res)
    open(os.path.join(R, 'vm-flags.txt'), 'w').write(flags)
    open(os.path.join(R, 'launch-env.txt'), 'w').write(env)
    open(os.path.join(R, 'stdout.log'), 'w').write(so)
    open(os.path.join(R, 'exit.txt'), 'w').write(ex)
    if oome: open(os.path.join(R, 'oome-thread.txt'), 'w').write(oome)
    with open(os.path.join(R, 'probe.csv'), 'w') as f:
        f.write('epoch_ms,latency_ms,outcome\n')
        for i in range(-20, 180):
            f.write('%d,%d,%s\n' % (T + 500 * i, 3, 'ok' if (probe_ok or i < 0) else 'err:timeout'))

def verdict(root):
    p = subprocess.run([sys.executable, '-I', os.path.join(H, 'verdict.py'), root], capture_output=True, text=True)
    if p.returncode != 0: return {'error': p.stderr[-300:]}
    return json.loads(p.stdout)

checks = []
def check(name, got, exp): checks.append((name, got == exp, got, exp))

def case(label, spec, exp_cat, exp_dt, extra=None):
    root = tempfile.mkdtemp(prefix='b30ka-')
    try:
        for name, kw in spec: mk(root, name, **kw)
        v = verdict(root)
        check(label + ' category', v.get('category'), exp_cat)
        check(label + ' dt', v.get('dt'), exp_dt)
        if extra: extra(v)
    finally:
        shutil.rmtree(root)

FI = dict(endpoint='HEAP', oome=OOME_FI)
case('A pass', [('DT-1', FI), ('DT-2', FI), ('DT-3', FI), ('DC-1', {})], 'yes', '3/3 heap OOM ("Java heap space")',
     lambda v: check('A dc', v['dc'], 'NONE'))
case('B survive', [('DT-1', {}), ('DT-2', {}), ('DT-3', {}), ('DC-1', {})], 'no – survives', '0/3 heap OOM ("Java heap space")')
case('C loss', [('DT-1', dict(probe_ok=False)), ('DT-2', {}), ('DT-3', {}), ('DC-1', {})], 'no – service loss only',
     '0/3 heap OOM ("Java heap space")')
case('D vmlimit', [('DT-1', dict(endpoint='VM')), ('DT-2', FI), ('DT-3', FI), ('DC-1', {})], 'mixed / conditional',
     '2/3 heap OOM ("Java heap space")', lambda v: check('D vmlimit count', v['dt_vmlimit'], 1))
def e_extra(v):
    r = {x['run']: x for x in v['runs']}
    check('E DT-2 garbled invalid', r['DT-2']['valid'], False)
    check('E DT-3 empty invalid', r['DT-3']['valid'], False)
    check('E DC heap 2048 invalid', r['DC-1']['valid'], False)
case('E malformed', [('DT-1', FI), ('DT-2', dict(garble=True)), ('DT-3', dict(empty=True)),
                     ('DC-1', dict(flags=FL % (2147483648, 16642998272)))], 'mixed / conditional', '1/3 heap OOM ("Java heap space")', e_extra)
case('F competing', [('DT-1', dict(endpoint='HEAP', oome=OOME_OTHER)), ('DT-2', FI), ('DT-3', FI), ('DC-1', {})],
     'mixed / conditional', '2/3 heap OOM ("Java heap space")',
     lambda v: check('F DT-1 endpoint', v['runs'][0]['endpoint'], 'COMPETING-HEAP'))
case('G env override', [('DT-1', dict(endpoint='HEAP', oome=OOME_FI, env='MAX_HEAP_SIZE=31744M\nEND\n')), ('DT-2', FI), ('DT-3', FI), ('DC-1', {})],
     'mixed / conditional', '2/3 heap OOM ("Java heap space")')
case('H control OOM', [('DT-1', FI), ('DT-2', FI), ('DT-3', FI), ('DC-1', FI)], 'mixed / conditional', '3/3 heap OOM ("Java heap space")')

# Independent read-back of the FH30 and FMAX frames (written from FrameDecoderCrc + Message + VIntCoding, not from u19peer)
SEED = b'\xfa\x2d\x55\xca'
def read_uvint(b, i):
    first = b[i]; extra = 0
    while extra < 8 and first & (0x80 >> extra): extra += 1
    v = first & (0xff >> extra)
    for k in range(extra): v = (v << 8) | b[i + 1 + k]
    return v, i + 1 + extra
def parse(hexs):
    f = bytes.fromhex(hexs)
    h3 = int.from_bytes(f[0:3], 'little'); ln = h3 & 0x1ffff; self_contained = bool(h3 & (1 << 17))
    payload = f[6:6 + ln]; crc = struct.unpack('<I', f[6 + ln:10 + ln])[0]
    assert crc == zlib.crc32(SEED + payload) & 0xffffffff and self_contained
    i = 0; mid, i = read_uvint(payload, i); i += 4; _, i = read_uvint(payload, i)
    verb, i = read_uvint(payload, i); flags, i = read_uvint(payload, i); np_, i = read_uvint(payload, i)
    ptype, i = read_uvint(payload, i); plen, i = read_uvint(payload, i); count, j = read_uvint(payload, i)
    return verb, np_, ptype, plen, count, len(payload) - j, len(f)
check('FH30 frame read-back (verb, params, type, len, count, bytes left, frame bytes)',
      parse('110002de6b770112345678a7103f00010005f040000000dc97a1bb'), (63, 1, 0, 5, 1073741824, 0, 27))
check('FMAX frame read-back', parse('110002de6b770112345678a7103f00010005f07ffffffd153859fd'), (63, 1, 0, 5, 2147483645, 0, 27))
sys.path.insert(0, H)
import u19peer
check('u19peer FH30 frame = vector', u19peer.frame(u19peer.kind_msg('FH30', 1, 0x12345678)).hex(),
      '110002de6b770112345678a7103f00010005f040000000dc97a1bb')

npass = sum(1 for c in checks if c[1])
for name, ok, got, exp in checks:
    print('%s %s%s' % ('OK  ' if ok else 'FAIL', name, '' if ok else '  got=%r exp=%r' % (got, exp)))
print('KA %s %d/%d' % ('PASS' if npass == len(checks) else 'FAIL', npass, len(checks)))
sys.exit(0 if npass == len(checks) else 1)
