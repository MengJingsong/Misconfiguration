# Stage-4 cluster-tier sampler (B3d, D1-8/D1-9) for order 38. Usage: python3 -I sampler.py <run-dir> <out.csv>
# Every 1 s: epoch ms, UTC time, phase (from <run>/phase), df avail of nnvol (statvfs f_bavail*f_frsize = df avail),
# du of name/current, in-progress edits file length (allocated) and valid bytes (up to the last non-0xFF byte),
# NameNode JMX FSState, LastWrittenTransactionId, resource-low tip flag. Every 5 s (thread): hdfs dfsadmin -safemode get.
import json, os, subprocess, sys, threading, time, urllib.request
RUN, OUT = sys.argv[1], sys.argv[2]
NNV = os.path.join(RUN, 'nnvol')
CUR = os.path.join(NNV, 'name', 'current')
stop_file = os.path.join(RUN, 'sampler.stop')

def jmx(q):
    try:
        with urllib.request.urlopen('http://localhost:9870/jmx?qry=' + q, timeout=2) as r:
            b = json.load(r).get('beans', [])
            return b[0] if b else {}
    except Exception:
        return None

def valid_len(path):
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2); end = f.tell()
            while end > 0:
                n = min(65536, end); f.seek(end - n); buf = f.read(n)
                s = buf.rstrip(b'\xff')
                if s: return end - n + len(s)
                end -= n
            return 0
    except OSError:
        return -1

def phase():
    try: return open(os.path.join(RUN, 'phase')).read().strip()
    except OSError: return ''

def dfsadmin_loop():
    with open(OUT.replace('.csv', '-safemode-get.csv'), 'a') as g:
        while not os.path.exists(stop_file):
            t = int(time.time() * 1000)
            try:
                p = subprocess.run([os.path.join(RUN, 'hadoop/bin/hdfs'), 'dfsadmin', '-safemode', 'get'],
                                   capture_output=True, text=True, timeout=20)
                s = (p.stdout.strip() or p.stderr.strip().splitlines()[-1] if (p.stdout or p.stderr) else '').replace(',', ';')
            except Exception as e:
                s = 'ERR ' + type(e).__name__
            g.write('%d,%s,%s\n' % (t, phase(), s)); g.flush()
            time.sleep(5)

threading.Thread(target=dfsadmin_loop, daemon=True).start()
new = not os.path.exists(OUT)
with open(OUT, 'a') as o:
    if new:
        o.write('ms,utc,phase,avail,du_current,inprog_name,inprog_len,inprog_valid,edits_total_len,FSState,txid,lowtip\n')
    while not os.path.exists(stop_file):
        t0 = time.time()
        st = os.statvfs(NNV); avail = st.f_bavail * st.f_frsize
        du = 0; ip = ''; iplen = -1; ipv = -1; etot = 0
        try:
            for n in os.listdir(CUR):
                p = os.path.join(CUR, n)
                try:
                    du += os.stat(p).st_blocks * 512
                except OSError:
                    continue
                if n.startswith('edits_'):
                    etot += os.path.getsize(p)
                if n.startswith('edits_inprogress_'):
                    ip = n; iplen = os.path.getsize(p); ipv = valid_len(p)
        except OSError:
            pass
        s = jmx('Hadoop:service=NameNode,name=FSNamesystemState')
        f = jmx('Hadoop:service=NameNode,name=FSNamesystem')
        i = jmx('Hadoop:service=NameNode,name=NameNodeInfo')
        fsstate = s.get('FSState', '') if s else 'down'
        txid = f.get('LastWrittenTransactionId', '') if f else ''
        tip = i.get('Safemode', '') if i else ''
        low = 'low' if 'Resources are low' in tip else ('other' if tip else '')
        o.write('%d,%s,%s,%d,%d,%s,%d,%d,%d,%s,%s,%s\n' % (int(t0 * 1000),
                time.strftime('%H:%M:%S', time.gmtime(t0)) + '.%03d' % int((t0 % 1) * 1000), phase(),
                avail, du, ip, iplen, ipv, etot, fsstate, txid, low))
        o.flush()
        time.sleep(max(0.0, 1.0 - (time.time() - t0)))
