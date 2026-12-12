import sys, re, json, datetime, os
# STW fraction over phase P (or hold) and the worst 60 s window, from PrintGCApplicationStoppedTime lines
for R in sys.argv[1:]:
    ev = [json.loads(l) for l in open(os.path.join(R, 'att.jsonl')) if l.startswith('{')]
    ph = {e['ev']: e['t'] for e in ev if e['ev'] in ('start','phaseA_end','phaseP_end','hold_end','phaseR_closed')}
    a = ph.get('phaseA_end'); b = ph.get('phaseP_end', ph.get('hold_end'))
    st = []
    for l in open(os.path.join(R, 'gc.log'), errors='replace'):
        m = re.match(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([-+]\d{4}): .*Total time for which application threads were stopped: ([0-9.]+) seconds', l)
        if m:
            t = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()
            st.append((t, float(m.group(3))))
    def frac(x, y): return sum(d for t, d in st if x <= t < y) / max(y - x, 1e-9)
    out = {'run': os.path.basename(R)}
    if a and b:
        out['stw_P'] = round(frac(a, b), 3)
        out['worst60_P'] = round(max((frac(t, t + 60) for t in [a + i for i in range(0, int(b - a - 59))]), default=0), 3)
    if 'start' in ph and a: out['stw_A'] = round(frac(ph['start'], a), 3)
    print(json.dumps(out))
