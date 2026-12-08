#!/usr/bin/env python3
"""U20 per-run summary (2026-12-08). usage: summarize.py <run dir> [<run dir> ...]
One line block per run: class, t_death - t_flood, handshakes ok (attacker side, last PROG per worker), peers held from MBEANCOUNT
((M - M0)/14 at the last JMX sample, and the max), heap used max (JMX), last heap after GC (gc.log), Full GC count, service-loss
share, dump: InboundMessageHandlers count and per-peer-class share of live bytes, attacker CPU/RSS max, probe, iptables / DNS /
SYN-SENT / outbound bean counts, sentinel ProcessedCount after the flood."""
import glob, json, os, re, sys

# design §2.5 H predicted per-peer classes (lambda classes not resolvable by name) and R0b's top-15 slope classes
DESIGN = ['byte[]', 'java.lang.String', 'javax.management.ObjectName', 'java.util.HashMap$Node', 'javax.management.ObjectName$Property',
          '[Ljavax.management.ObjectName$Property;', 'org.apache.cassandra.metrics.CassandraMetricsRegistry$MetricName',
          'org.apache.cassandra.metrics.CassandraMetricsRegistry$JmxGauge', 'com.sun.jmx.mbeanserver.NamedObject',
          'com.sun.jmx.mbeanserver.StandardMBeanSupport', 'java.util.concurrent.ConcurrentHashMap$Node',
          'org.apache.cassandra.net.InboundCounters', 'org.apache.cassandra.net.InboundMessageHandlers']
R0TOP = DESIGN + ['org.apache.cassandra.net.ManyToOneConcurrentLinkedQueue', '[Ljava.util.HashMap$Node;']

def rd(p):
    try: return open(p, errors='replace').read()
    except OSError: return ''

def one(R):
    out = ['== %s' % os.path.basename(R.rstrip('/'))]
    res = rd(R + '/result.txt'); out += ['  ' + l for l in res.splitlines() if not l.startswith('ipt_')]
    m = re.search(r't_flood=(\d+)', res); tf = int(m.group(1)) if m else None
    # attacker side
    last = {}
    for l in rd(R + '/flood.log').splitlines():
        if l.startswith('PROG'):
            w = re.search(r'w=(\d+)', l).group(1); last[w] = l
    ok = sum(int(re.search(r' ok=(\d+)', l).group(1)) for l in last.values())
    starts = [l for l in rd(R + '/flood.log').splitlines() if l.startswith('START')]
    fin = re.findall(r'^FINAL t=(\d+)', rd(R + '/flood.log'), re.M)
    if tf and fin: out.append('  flood duration %.1f s, ok=%d, rate %.0f/s' % ((int(fin[0]) - tf) / 1000, ok, ok * 1000 / max(1, int(fin[0]) - tf)))
    # JMX poll
    rows = [l.split(',') for l in rd(R + '/jmx-poll.csv').splitlines() if l and l[0].isdigit()]
    good = [r for r in rows if len(r) >= 6 and r[1].isdigit()]
    m0 = re.search(r'M_pre=(\d+)', res); m0 = int(m0.group(1)) if m0 else None
    if good and m0:
        mb = [int(r[1]) for r in good]; hu = [int(r[2]) for r in good if r[2].isdigit()]
        out.append('  JMX: samples %d; MBEANCOUNT last %d (peers held (M-M0)/14 = %.1f), max %d (%.1f); heap used max %.1f MiB; G1 Old count last %s time %s ms'
                   % (len(good), mb[-1], (mb[-1] - m0) / 14, max(mb), (max(mb) - m0) / 14, max(hu) / 2**20, good[-1][3], good[-1][4]))
        if tf:
            before = [r for r in good if int(r[0]) <= tf]
            if before: out.append('  JMX at t_flood: MBEANCOUNT %s heap %.1f MiB' % (before[-1][1], int(before[-1][2]) / 2**20))
    # gc.log heap after GC
    gcl = ''.join(rd(f) for f in sorted(glob.glob(R + '/logs/gc.log*')))
    aft = re.findall(r'GC\(\d+\) Pause (\S+ \(.*?\)).*? (\d+)M->(\d+)M\((\d+)M\) ([\d.]+)ms', gcl)
    full = [a for a in aft if a[0].startswith('Full')]
    if aft:
        mx = max(int(a[2]) for a in aft)
        out.append('  gc.log: pauses %d, Full %d; last after-GC %sM of %sM; max after-GC %dM; last Full: %s' % (
            len(aft), len(full), aft[-1][2], aft[-1][3], mx, (full[-1][1] + '->' + full[-1][2] + 'M ' + full[-1][4] + 'ms') if full else '-'))
        # plateau: after-GC values in the last 300 s of the log (young + mixed + full)
    gs = rd(R + '/gcshare.txt').strip().splitlines()
    if gs: out.append('  gcshare: ' + ' | '.join(l.strip() for l in gs if 'longest' in l.lower() or 'span' in l.lower())[:300])
    # dump
    hs = rd(R + '/hprofscan.txt')
    if hs.strip():
        try:
            j = json.loads(hs[hs.index('{'):]); tot = j['total_shallow_bytes']
            cls = {n: (c, b) for n, c, b in j['top40']}; cls.update({n: tuple(v) for n, v in j['named'].items()})
            d = sum(cls[c][1] for c in DESIGN if c in cls); r = sum(cls[c][1] for c in R0TOP if c in cls)
            out.append('  dump: live (shallow) %.1f MiB; design per-peer classes %.1f MiB (%.1f%%); with R0b top-15 %.1f MiB (%.1f%%); '
                       'InboundMessageHandlers %s, InternodeInboundMetrics %s, ObjectName %s, MetricName %s'
                       % (tot / 2**20, d / 2**20, 100 * d / tot, r / 2**20, 100 * r / tot,
                          cls.get('org.apache.cassandra.net.InboundMessageHandlers', ('-',))[0],
                          cls.get('org.apache.cassandra.metrics.InternodeInboundMetrics', ('-',))[0],
                          cls.get('javax.management.ObjectName', ('-',))[0],
                          cls.get('org.apache.cassandra.metrics.CassandraMetricsRegistry$MetricName', ('-',))[0]))
        except Exception as e:
            out.append('  dump: hprofscan parse error %s (see hprofscan.txt)' % e)
    th = rd(R + '/oome-thread.txt').strip().splitlines()
    if th: out.append('  OOM thread: ' + ' / '.join(x.strip() for x in th[:4])[:400])
    po = rd(R + '/post.txt').strip()
    if po: out.append('  post: ' + po.replace('\n', '; ')[:200])
    # sampler
    srows = [l.split(',') for l in rd(R + '/sampler.csv').splitlines()[1:] if l and l[0].isdigit()]
    if srows:
        def mx(i): return max((float(r[i]) for r in srows if len(r) > i and r[i].replace('.', '', 1).isdigit()), default=0)
        out.append('  sampler: daemon RSS max %.0f MiB; attacker procs max %d, CPU max %.0f%%, RSS max %.0f MiB; timewait max %d; SYN-SENT testnet max %d; estab :7000 max %d'
                   % (mx(1) / 1024, mx(4), mx(5), mx(6) / 1024, mx(8), mx(9), mx(10)))
    ip0 = rd(R + '/ipt-pre.txt').splitlines(); ip1 = rd(R + '/ipt-post.txt').splitlines()
    d = []
    for a, b in zip(ip0, ip1):
        pa = int(re.search(r'pkts=(\d+)', a).group(1)); pb = int(re.search(r'pkts=(\d+)', b).group(1))
        d.append('%s %d' % (' '.join(a.split()[:2]), pb - pa))
    if d: out.append('  iptables delta pkts: ' + '; '.join(d))
    dn = rd(R + '/dns-run.txt').splitlines()
    if dn: out.append('  ' + dn[0])
    cp = rd(R + '/conn-pre.txt').strip(); cq = rd(R + '/conn-post.txt').strip()
    out.append('  outbound type=Connection beans pre/post: %s / %s' % (cp, cq or '-'))
    sc = rd(R + '/system-counts.txt').strip().splitlines()
    if sc: out.append('  system.log: ' + '; '.join(sc[:4])[:300])
    return '\n'.join(out)

for R in sys.argv[1:]:
    print(one(R))
