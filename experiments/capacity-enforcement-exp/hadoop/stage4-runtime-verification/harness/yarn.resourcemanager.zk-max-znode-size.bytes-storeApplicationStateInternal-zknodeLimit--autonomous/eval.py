#!/usr/bin/env python3
# Order 65 stage-4 evaluation of the frozen A3/A4 (unit) and A7/A8 (cluster) criteria.
# Usage: eval.py unit <znl-lines.txt> | eval.py cluster <arms.csv> <readings.csv>
import sys, csv

def unit(path):
    rows = {}
    for ln in open(path):
        f = ln.strip().split(',')
        if f[0] != 'ZNL':
            continue
        L, lab, seq, n, s, threw, dl, da, dz, pl = int(f[1]), f[2], f[3], int(f[4]), int(f[5]), f[6], f[7], int(f[8]), int(f[9]), int(f[10])
        rows[(L, lab)] = dict(s=s, threw=threw, dl=dl, da=da, dz=dz, pl=pl)
    ok_all = True
    SLE = 'org.apache.hadoop.yarn.server.resourcemanager.recovery.StoreLimitException'
    def chk(key, target, stored, upd=False, side=False):
        nonlocal ok_all
        r = rows.get(key)
        if r is None:
            print(key, 'MISSING'); ok_all = False; return
        L = key[0]
        res = []
        if target is not None:
            res.append(('S==target', r['s'] == target))
        if upd:
            res += [('threw -', r['threw'] == '-'), ('dataLength==S', r['dl'] == str(r['s'])), ('dApprox==50001', r['da'] == 50001), ('dZnodes==0', r['dz'] == 0), ('dataLength>L', r['dl'] != 'null' and int(r['dl']) > L)]
        elif stored:
            res += [('threw -', r['threw'] == '-'), ('dataLength==S', r['dl'] == str(r['s'])), ('dApprox==S+pathLen', r['da'] == r['s'] + r['pl']), ('dZnodes==1', r['dz'] == 1), ('S<=L', r['s'] <= L)]
        elif side:
            res += [('not SLE', r['threw'] != SLE), ('null', r['dl'] == 'null'), ('dApprox==0', r['da'] == 0), ('dZnodes==0', r['dz'] == 0)]
        else:
            res += [('SLE', r['threw'] == SLE), ('null', r['dl'] == 'null'), ('dApprox==0', r['da'] == 0), ('dZnodes==0', r['dz'] == 0), ('S>L', r['s'] > L)]
        good = all(v for _, v in res)
        if not side:
            ok_all &= good
        print(f"{key[0]:>8} {key[1]:<16} S={r['s']:<8} threw={r['threw'].split('.')[-1]:<28} dataLength={r['dl']:<8} dApprox={r['da']:<8} dZn={r['dz']} -> {'holds' if good else 'MISS ' + str([k for k, v in res if not v])}{' (side row)' if side else ''}")
    for L in (65536, 262144):
        chk((L, 'S0'), None, True)
        chk((L, 'Lm1'), L - 1, True); chk((L, 'L'), L, True)
        chk((L, 'Lp1'), L + 1, False); chk((L, 'Lp50000'), L + 50000, False)
        if L == 262144:
            chk((L, 'cross115536'), 115536, True)
        chk((L, 'updLm1toLp50000'), L + 50000, None, upd=True)
    D = 1048576
    chk((D, 'S0'), None, True); chk((D, 'Lm16384'), D - 16384, True); chk((D, 'Lp1'), D + 1, False)
    chk((D, 'Lm1'), D - 1, False, side=True)
    print('all verdict criteria (A3 rows except the default L-1 side row):', 'hold' if ok_all else 'DO NOT hold')

def cluster(arms_p, rd_p):
    arms = {r['label']: r for r in csv.DictReader(open(arms_p), fieldnames='label,L,P,k,app,rc,state,fs,S_create,dv_create,S_final,dv_final,S_debug,diagkey,S_log,S_upd,ntx'.split(','))}
    rd = {}
    for r in csv.reader(open(rd_p)):
        rd[r[0]] = dict(approx=int(r[2]), znodes=int(r[3]), zxid=r[4], log=int(r[5]), B=int(r[6]), tot=int(r[7]))
    def S(a):
        if a.get('S_log'):  # A9: create transaction's data length
            return int(a['S_log']), 'accepted'
        if a['S_debug']:
            return int(a['S_debug']), 'refused'
        return None, 'other'
    out = {}
    ok_all = True
    for lab, a in arms.items():
        L = int(a['L']); P = int(a['P']); k = int(a['k']); s, kind = S(a)
        d = {x: rd[lab + '.R1'][x] - rd[lab + '.R0'][x] for x in ('approx', 'znodes', 'log', 'B', 'tot')}
        res = []
        if kind == 'accepted':
            sf = int(a['S_final']) if a['S_final'] not in ('', 'absent') else -1
            res += [('rc0', a['rc'] == '0'), ('FINISHED', a['state'] == 'FINISHED'), ('SUCCEEDED', a['fs'] == 'SUCCEEDED'),
                    ('S<=L', s <= L), ('dv_final>=1', a['dv_final'] not in ('', '0') and a['S_final'] != 'absent'), ('Sf>=S', sf >= s),
                    ('dApprox band', sf + 63 <= d['approx'] <= sf + 63 + 16384), ('dZnodes 1..4', 1 <= d['znodes'] <= 4),
                    ('dLog band', s + sf <= d['log'] <= s + sf + 65536), ('d[B>=0.9Sf', d['B'] >= 0.9 * sf)]
            ups = [int(x) for x in (a.get('S_upd') or '').split(';') if x]
            extra = f"Sf={sf} upd={ups} maxWrite-L={max([s] + ups) - L} d[B/(S+Sf)={d['B'] / (s + sf):.2f} dLog-(S+Sf)={d['log'] - s - sf}"
        elif kind == 'refused':
            res += [('rc!=0', a['rc'] != '0'), ('FAILED', a['state'] == 'FAILED'), ('diag key', int(a['diagkey']) >= 1), ('S>L', s > L),
                    ('no znode', a['S_create'] == 'absent' and a['S_final'] == 'absent' and a.get('ntx', '0') == '0'), ('dApprox==0', d['approx'] == 0),
                    ('dZnodes==0', d['znodes'] == 0), ('dLog<=8192', d['log'] <= 8192), ('|d[B|<=65536', abs(d['B']) <= 65536)]
            extra = ''
        else:
            res.append(('S observed', False)); extra = ''
        good = all(v for _, v in res)
        ok_all &= good
        out[lab] = (s, kind)
        print(f"{lab:<4} L={L:<8} P={P:<7} k={k:<2} S={s} {kind:<8} dApprox={d['approx']:<8} dZn={d['znodes']:<2} dLog={d['log']:<8} d[B={d['B']:<9} dTotal={d['tot']:<9} {extra} -> {'holds' if good else 'MISS ' + str([x for x, v in res if not v])}")
    # workload check (reported only)
    for base, labs in (('K1', ('K2', 'K3')), ('K7', ('K8', 'K9', 'K10'))):
        s0 = out.get(base, (None,))[0]
        for lab in labs:
            if lab in arms and s0 is not None and out[lab][0] is not None:
                k = int(arms[lab]['k']); dlt = out[lab][0] - s0 - int(arms[lab]['P'])
                print(f"workload check {lab}: S - S0 - P = {dlt} (band [0, {32 * k + 64}]) -> {'in' if 0 <= dlt <= 32 * k + 64 else 'OUT'}")
    k5 = 'K5r' if 'K5r' in arms else 'K5'
    L = 131072
    s5 = out.get(k5, (None,))[0]; s6 = out.get('K6', (None,))[0]
    print(f"boundary: {k5} S={s5} ({out.get(k5, (0, '?'))[1]}) in [L-512, L]: {s5 is not None and L - 512 <= s5 <= L and out[k5][1] == 'accepted'}; "
          f"K6 S={s6} ({out.get('K6', (0, '?'))[1]}) in [L+1, L+512]: {s6 is not None and L + 1 <= s6 <= L + 512 and out['K6'][1] == 'refused'}")
    print(f"same P=256000: K3 {out.get('K3')} at 131072, K8 {out.get('K8')} at 524288")
    if k5 in arms and arms[k5]['S_final'] not in ('', 'absent'):
        print(f"bypass: S_f({k5}) = {arms[k5]['S_final']} vs L = {L}: {'> L' if int(arms[k5]['S_final']) > L else '<= L'}")
    print('all per-arm criteria:', 'hold' if ok_all else 'DO NOT hold')

if __name__ == '__main__':
    if sys.argv[1] == 'unit':
        unit(sys.argv[2])
    else:
        cluster(sys.argv[2], sys.argv[3])
