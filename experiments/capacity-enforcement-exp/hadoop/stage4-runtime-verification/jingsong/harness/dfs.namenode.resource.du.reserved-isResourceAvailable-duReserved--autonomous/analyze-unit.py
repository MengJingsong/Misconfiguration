# Unit-tier analysis for order 38 (B2f as amended D1-4): reads run1/unit/{o38-readings.csv,o38-usamples.csv,nn-resource-lines.txt}
import calendar, re, sys, time
D = sys.argv[1]
MIB = 1048576
rows = [l.rstrip('\n').split(',') for l in open(D + '/o38-readings.csv')]
def kv(r):
    return dict(x.split('=', 1) for x in r if '=' in x)
def find(tag, what):
    return [r for r in rows if len(r) > 3 and r[2] == tag and r[3] == what]
print('== checker')
for r in rows:
    if r[2] == 'checker': print('  ', ','.join(r[3:]))
cal = kv(find('trip', 'calib')[0]); b = float(cal['b']); ops200 = float(cal['ops_per_200ms'])
setup = kv(find('trip', 'setup')[0]); R = int(setup['R'])
af = kv(find('trip', 'after-filler')[0]); tr = kv(find('trip', 'trip')[0])
fse = find('trip', 'first-SafeModeException')[0]; fk = kv(fse)
H = int(af['U']) - R
dE = int(tr['E']) - int(af['E']); dV = int(tr['V']) - int(af['V'])
bound = 8 * MIB + MIB + b * ops200
print('== tripped run: b=%.2f B/op ops_per_200ms=%.1f R=%d headroom H=U_after_filler-R=%d (%.3f MiB)' % (b, ops200, R, H, H / MIB))
print('   ops to trip=%s  dE(filler->trip)=%d (%.3f MiB)  dV(written)=%d (%.3f MiB)  bound 8MiB+1MiB+b*ops200=%d (%.3f MiB)  dE<=bound: %s'
      % (fk['i'], dE, dE / MIB, dV, dV / MIB, bound, bound / MIB, dE <= bound))
lo = R - MIB - b * ops200
print('   U at trip=%s  R-U=%d  in [R-1MiB-b*ops200, R) = [%d, %d): %s' % (tr['U'], R - int(tr['U']), lo, R, lo <= int(tr['U']) < R))
# background sampler: first U < R
us = [(l.split(',')[1], int(l.split(',')[2]), int(l.split(',')[3])) for l in open(D + '/o38-usamples.csv')]
trip_us = [(t, u) for g, t, u in us if g == 'trip']
first_below = next(((t, u) for t, u in trip_us if u < R), None)
def logms(line):
    m = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})', line)
    return calendar.timegm(time.strptime(m.group(1), '%Y-%m-%d %H:%M:%S')) * 1000 + int(m.group(2))
lines = open(D + '/nn-resource-lines.txt').read().splitlines()
mon = [l for l in lines if 'NameNodeResourceMonitor' in l]
enter = next(l for l in mon if 'Entering safe mode' in l)
warn_mon = next(l for l in mon if 'below the configured reserved amount' in l)
print('   first background U<R: t=%d U=%d' % first_below)
print('   monitor WARN at %d: %s' % (logms(warn_mon), warn_mon[warn_mon.find(' - ') + 3:][:160]))
print('   "Entering safe mode" at %d (= %+d ms after first U<R); last successful op ended at %s (%+d ms vs entering)'
      % (logms(enter), logms(enter) - first_below[0], fk['lastOkMs'], int(fk['lastOkMs']) - logms(enter)))
print('   first SafeModeException msg: %s' % fse[-1][:140])
# post-trip
post = [kv(r) for r in rows if len(r) > 3 and r[2] == 'trip' and r[3] == 'post']
res = [p['res'] for p in post]
Es = {p['E'] for p in post}; Ts = {p['txid'] for p in post}; Us = [int(p['U']) for p in post]
print('== post-trip 30 s: calls=%d results=%s  E values=%s txid values=%s  U range=%d..%d (spread %d B)'
      % (len(post), sorted(set(res)), Es, Ts, min(Us), max(Us), max(Us) - min(Us)))
print('   ', ','.join(find('trip', 'post-summary')[0][3:]), '|', ','.join(find('trip', 'recovery')[0][3:]))
ar = kv(find('trip', 'after-recovery')[0]); print('   after-recovery txid=%s (trip txid %s)' % (ar['txid'], tr['txid']))
# control
caf = kv(find('ctl', 'after-filler')[0]); cend = kv(find('ctl', 'end-no-trip')[0])
cdE = int(cend['E']) - int(caf['E']); cdV = int(cend['V']) - int(caf['V'])
print('== control R=0: ops=%s  SafeModeException rows=%d  dE=%d (%.3f MiB)  dV=%d (%.3f MiB)  1.5 x tripped dE=%.3f MiB  U end=%s'
      % (cend['i'], len(find('ctl', 'first-SafeModeException')), cdE, cdE / MIB, cdV, cdV / MIB, 1.5 * dE / MIB, cend['U']))
ops = [kv(r) for r in rows if len(r) > 3 and r[2] == 'ctl' and r[3] == 'op']
mid = next(o for o in ops if int(o['i']) >= int(fk['i']))
print('   control at the tripped run\'s op count i=%s: dE=%.3f MiB (tripped run stopped at %.3f MiB); safe ever true: %s'
      % (mid['i'], (int(mid['E']) - int(caf['E'])) / MIB, dE / MIB, any(o['safe'] == 'true' for o in ops)))
# noise guard: jumps > 2 MiB in background samples
for g in ('trip', 'ctl'):
    s = [(t, u) for gg, t, u in us if gg == g]
    jumps = [(s[i][0], s[i][1] - s[i - 1][1]) for i in range(1, len(s)) if abs(s[i][1] - s[i - 1][1]) > 2 * MIB]
    print('== noise guard %s: %d samples, jumps > 2 MiB: %s' % (g, len(s), [(t, round(d / MIB, 3)) for t, d in jumps]))
