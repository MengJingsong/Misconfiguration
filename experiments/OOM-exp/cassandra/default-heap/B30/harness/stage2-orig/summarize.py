#!/usr/bin/env python3
"""U19 (2026-12-08; adapted from U18's summarize.py): one line per run from the raw run folders (result.txt, stdout-oom.txt,
oome-thread.txt, jfr-alloc.txt, gc-full.txt, gc-tail.txt, system-stack.txt, system-excerpt.txt, post.txt).
Usage: python3 -I summarize.py /mydata/s4/u19/runs > summary.txt"""
import os, re, sys
root = sys.argv[1]
def rd(p):
    try: return open(p, errors='replace').read()
    except OSError: return ''
runs = sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, 'result.txt')))
for r in runs:
    R = os.path.join(root, r); res = rd(R + '/result.txt')
    g = lambda pat, s=res, d='': (re.search(pat, s) or [None, d])[1]
    cls = g(r'class=(\S+)'); heap = g(r'heap=(\d+)'); kind = g(r'kind=(\S+)'); build = g(r'build=(\S+)')
    dt = g(r'dt_ms=(\d+)', d='-'); post = g(r'post: (.*)', d='-'); mid = g(r'mid: (.*)', d='-'); probe = g(r'(probe all .*)', d='-')
    s12 = g(r'(S1=\S+ S2=\S+)'); cl = g(r'client: (.*)', d='-')
    so = rd(R + '/stdout-oom.txt')
    banner = 'VM-limit' if 'Requested array size exceeds VM limit' in so else ('heap-space' if 'Java heap space' in so else 'none')
    ot = [l.strip()[3:] for l in rd(R + '/oome-thread.txt').splitlines() if l.strip().startswith('at ')]
    top = ' <- '.join(re.sub(r'org\.apache\.cassandra\.|java\.util\.', '', x) for x in ot[1:4]) if ot else '-'
    jf = rd(R + '/jfr-alloc.txt')
    big = re.findall(r'allocationSize=(\d+) class=(\S+) thread=(\S+)\n\s+at (\S+) line (\d+)\n\s+at (\S+) line (\d+)', jf)
    u = ';'.join('%s %s@%s:%s' % (a, c, (m2 if m.startswith('java.') else m).split('.')[-1], (l2 if m.startswith('java.') else ln))
                 for a, c, t, m, ln, m2, l2 in big if int(a) > 8 << 20) or ('-' if not jf else 'none>8MiB')
    full = len(re.findall(r'Pause Full', rd(R + '/gc-full.txt')))
    hum = re.findall(r'Humongous regions: (\d+)->(\d+)', rd(R + '/gc-tail.txt')); hmax = max([int(a) for a, b in hum] + [0])
    st = rd(R + '/system-stack.txt')
    err = 'term-conn' if 'terminating connection' in st else ('deser' if 'while deserializing' in st else '-')
    eof = re.search(r'EOFException: (.*)', st)
    gw = 'ClusterName-mismatch' if 'ClusterName mismatch' in rd(R + '/system-excerpt.txt') else ''
    dump = re.search(r'size=(\d+) sha256=(\w+)', rd(R + '/post.txt'))
    print('%-12s %-4s %6s %-5s %-8s dt_ms=%-6s banner=%-10s oome=%s | %s | %s | mid:%s | post:%s | client:%s | JFR>8MiB:%s | FullGC=%d hum_max=%d | ERR:%s EOF:%s %s | dump:%s'
          % (r, build, heap, kind, cls, dt, banner, top, s12, probe, mid, post, cl, u, full, hmax, err,
             eof.group(1) if eof else '-', gw, ('%s B %s' % dump.groups()) if dump else '-'))
