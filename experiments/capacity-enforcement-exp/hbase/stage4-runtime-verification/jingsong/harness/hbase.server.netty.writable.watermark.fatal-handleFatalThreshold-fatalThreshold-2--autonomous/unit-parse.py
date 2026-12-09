#!/usr/bin/env python3
"""Unit-tier (B2) band checker for case
hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.

Usage: unit-parse.py [--u1 F,F,..] [--u2 F,F] [--reps N] [--no-k5] <u1-output.txt> [<u2-output.txt>]
Reads the surefire -output.txt files of TestFatalWatermarkCap (lines starting with 'S4 ' and the
RS WARN lines of NettyRpcServerChannelWritabilityHandler) and prints one line per band:
  BAND <id> <run> PASS|FAIL|MISSING <detail>
then 'UNIT VERDICT <Confirmed|Refuted|Partial|Not confirmed>' (frozen rules in case-amended.md B2f/B2g).
Only lines that START with 'S4 ' (after an optional surefire prefix) are readings; an echoed source line
or a log message that merely contains 'S4' is ignored.
"""
import re
import sys

CB = 16 * 65563            # cell block bytes (16 cells x (4 + 65559))
ENTRY = 96                 # Netty ChannelOutboundBuffer entry overhead (4.1.131)
S_LO, S_HI = CB + ENTRY, CB + ENTRY + 64   # per-write increment S' band (header+PB <= 64 B)
TASK = 40                  # WriteTask estimate for a non-ByteBuf message: 8 + 32
WMEM_MAX = 4194304         # net.ipv4.tcp_wmem max on pc99
RELAY = 262144             # relay receive buffer (65536, kernel-doubled) + slack
MEM_ALLOW = 1048576        # pinned direct memory left after the close (< one response)
N = 64

args = sys.argv[1:]
U1 = [0, 524288, 4194304, 16777216, 33554432]
U2 = [0, 16777216]
REPS = 3
K5 = True
files = []
while args:
    a = args.pop(0)
    if a == '--u1':
        U1 = [int(x) for x in args.pop(0).split(',') if x]
    elif a == '--u2':
        U2 = [int(x) for x in args.pop(0).split(',') if x]
    elif a == '--reps':
        REPS = int(args.pop(0))
    elif a == '--no-k5':
        K5 = False
    else:
        files.append(a)

KV = re.compile(r'(\w+)=(\S+)')
WARN = re.compile(r'WARN .*NettyRpcServerChannelWritabilityHandler.*Closing connection because outbound '
                  r'buffer size of (\d+) exceeds fatal threshold of (\d+)')
K5WARN = re.compile(r'WARN .*Detected a hbase\.server\.netty\.writable\.watermark\.fatal value of 16777216, '
                    r'which is lower than the hbase\.server\.netty\.writable\.watermark\.high value of 16777216, ignoring')
S4LINE = re.compile(r'^(?:\[[^\]]*\]\s*)?S4 (.*)$')

summ = {}      # (tier, F, rep) -> dict
samples = {}   # (tier, F, rep) -> list of dict
warns = {}     # (tier, F, rep) -> list of (value, threshold)
k5 = {}
malformed = []
pending_warns = []
k5warn = False


def toint(d, k):
    try:
        return int(d[k])
    except (KeyError, ValueError):
        return None


for fn in files:
    try:
        lines = open(fn, errors='replace').read().splitlines()
    except OSError as e:
        print(f'INPUT {fn} UNREADABLE {e}')
        continue
    for ln in lines:
        m = WARN.search(ln)
        if m:
            pending_warns.append((int(m.group(1)), int(m.group(2))))
            continue
        if K5WARN.search(ln):
            k5warn = True
            continue
        m = S4LINE.match(ln)
        if not m:
            continue
        body = m.group(1)
        parts = body.split()
        kind = parts[0] if parts else ''
        d = dict(KV.findall(body))
        if kind in ('SAMPLE', 'SUMMARY', 'HOLDEND'):
            if len(parts) < 2 or parts[1] not in ('U1', 'U2') or toint(d, 'F') is None or toint(d, 'rep') is None:
                malformed.append(ln)
                continue
            key = (parts[1], int(d['F']), int(d['rep']))
            if kind == 'SAMPLE':
                samples.setdefault(key, []).append(d)
            elif kind == 'SUMMARY':
                summ[key] = d
                warns[key] = pending_warns
                pending_warns = []
        elif kind == 'K5':
            k5 = d
        elif kind in ('START', 'END', 'WARMUP'):
            if kind == 'WARMUP' and 'begin' in body:
                pending_warns = []
        else:
            malformed.append(ln)

results = []


def band(bid, run, ok, detail):
    st = 'MISSING' if ok is None else ('PASS' if ok else 'FAIL')
    results.append((bid, run, st, detail))
    print(f'BAND {bid} {run} {st} {detail}')


for ln in malformed:
    print(f'MALFORMED {ln[:200]}')

refuted = False
# ---------------- U1 ----------------
for F in U1:
    peaks = []
    for rep in range(1, REPS + 1):
        key = ('U1', F, rep)
        run = f'U1/F={F}/rep={rep}'
        d = summ.get(key)
        if d is None:
            band('U1-run', run, None, 'no SUMMARY line')
            continue
        S = toint(d, 'S'); peak = toint(d, 'peak'); acc = toint(d, 'accepted')
        rej = toint(d, 'rejBefore'); ctr = toint(d, 'counter'); okc = toint(d, 'okCalls')
        fc = toint(d, 'failedCalls'); p0 = toint(d, 'pinned0'); pp = toint(d, 'pinnedPeak')
        pe = toint(d, 'pinnedEnd')
        if None in (S, peak, acc, rej, ctr, okc, fc, p0, pp, pe):
            band('U1-run', run, None, 'SUMMARY field missing or not a number')
            continue
        peaks.append(peak)
        band('U1-S', run, S_LO <= S <= S_HI, f'S={S} band=[{S_LO},{S_HI}]')
        sm = samples.get(key, [])
        if F == 0:
            band('U1-acc', run, acc == N, f'accepted={acc} expect={N}')
            band('U1-peak', run, peak == N * S, f'peak={peak} expect=64*S={N * S}')
            band('U1-ctr', run, ctr == 0, f'counter={ctr} expect=0')
            band('U1-calls', run, okc == N, f'okCalls={okc} expect={N}')
            band('U1-warn', run, len(warns.get(key, [])) == 0, f'warnLines={len(warns.get(key, []))} expect=0')
            band('U1-memF0', run, pp - p0 >= N * (S - ENTRY), f'pinnedPeak-pinned0={pp - p0} expect>={N * (S - ENTRY)}')
        else:
            exp_acc = -(-F // S)
            band('U1-acc', run, acc == exp_acc, f'accepted={acc} expect=ceil(F/S)={exp_acc}')
            okp = F <= peak < F + S and peak == acc * S
            if peak >= F + S:
                refuted = True
            band('U1-peak', run, okp, f'peak={peak} expect in [F,F+S)=[{F},{F + S}) and =accepted*S')
            w = warns.get(key, [])
            band('U1-rej', run, rej == peak and rej >= F and len(w) == 1 and w[0][0] == rej and w[0][1] == F,
                 f'rejBefore={rej} warn={w} expect rejBefore=peak>=F, one WARN with that value')
            # every write after the rejected one sees 0 and is not accepted
            after_ok = True
            seen = False
            for x in sm:
                if seen and not (x.get('before') == '0' and x.get('after') == '0' and x.get('open') == '0'):
                    after_ok = False
                if x.get('open') == '1' and int(x.get('after', '0')) <= int(x.get('before', '0')):
                    seen = True
            if not sm:
                band('U1-after', run, None, 'no SAMPLE lines')
            else:
                band('U1-after', run, after_ok and seen, f'samples={len(sm)} rejectedSeen={seen}')
            band('U1-ctr', run, ctr == 1, f'counter={ctr} expect=1')
            if ctr == 0 and peak >= F:
                refuted = True
            band('U1-calls', run, fc == N, f'failedCalls={fc} expect={N}')
            band('U1-memRel', run, pe - p0 <= MEM_ALLOW, f'pinnedEnd-pinned0={pe - p0} expect<={MEM_ALLOW}')
            if pe - p0 > MEM_ALLOW:
                refuted = True
    if len(peaks) == REPS:
        band('U1-repeat', f'U1/F={F}', len(set(peaks)) == 1, f'peaks={peaks} expect identical')

# ---------------- U2 ----------------
for F in U2:
    for rep in range(1, REPS + 1):
        key = ('U2', F, rep)
        run = f'U2/F={F}/rep={rep}'
        d = summ.get(key)
        if d is None:
            band('U2-run', run, None, 'no SUMMARY line')
            continue
        mx = toint(d, 'maxSample'); last = toint(d, 'lastHoldSample'); ctr = toint(d, 'counter')
        okc = toint(d, 'okCalls'); fc = toint(d, 'failedCalls'); p0 = toint(d, 'pinned0'); pe = toint(d, 'pinnedEnd')
        if None in (mx, last, ctr, okc, fc, p0, pe):
            band('U2-run', run, None, 'SUMMARY field missing or not a number')
            continue
        w = warns.get(key, [])
        Sx = S_HI  # upper bound of S'
        if F == 0:
            lo = N * S_LO - WMEM_MAX - RELAY
            band('U2-plateau', run, mx >= lo, f'maxSample={mx} expect>={lo}')
            band('U2-ctr', run, ctr == 0 and len(w) == 0, f'counter={ctr} warnLines={len(w)} expect 0/0')
            band('U2-calls', run, okc == N, f'okCalls={okc} expect={N} after the gate opens')
        else:
            hi = F + Sx + N * TASK
            band('U2-warn', run, len(w) == 1 and F <= w[0][0] < hi and w[0][1] == F,
                 f'warn={w} expect one value in [{F},{hi})')
            if any(v >= hi for v, _ in w):
                refuted = True
            band('U2-max', run, mx < hi, f'maxSample={mx} expect<{hi}')
            if mx >= hi:
                refuted = True
            band('U2-ctr', run, ctr == 1, f'counter={ctr} expect=1')
            band('U2-closed', run, last == 0, f'lastHoldSample={last} expect=0 (channel closed)')
            band('U2-calls', run, fc == N, f'failedCalls={fc} expect={N}')
            band('U2-memRel', run, pe - p0 <= MEM_ALLOW, f'pinnedEnd-pinned0={pe - p0} expect<={MEM_ALLOW}')

# ---------------- K5 ----------------
if K5:
    v = toint(k5, 'fatalAfterConstruction') if k5 else None
    if v is None:
        band('K5', 'K5', None, 'no K5 line')
    else:
        band('K5', 'K5', v == 0 and k5warn, f'fatalAfterConstruction={v} ignoringWARN={k5warn}')

n_fail = sum(1 for r in results if r[2] == 'FAIL')
n_miss = sum(1 for r in results if r[2] == 'MISSING')
print(f'COUNTS pass={sum(1 for r in results if r[2] == "PASS")} fail={n_fail} missing={n_miss} malformed={len(malformed)}')
if refuted:
    verdict = 'Refuted'
elif n_fail == 0 and n_miss == 0 and results:
    verdict = 'Confirmed'
elif not results or n_miss == len(results):
    verdict = 'Not confirmed'
else:
    verdict = 'Partial'
print(f'UNIT VERDICT {verdict}')
