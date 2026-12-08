#!/usr/bin/env python3
"""Source-derived predictions for TestSaslChallengeDecoderCap rows (written before the freeze, 2026-12-08).
Mirrors Netty 4.1.131 (shaded in hbase-thirdparty 4.1.14): ByteToMessageDecoder.MERGE_CUMULATOR, expandCumulation,
channelRead's finally (release when not readable), AbstractByteBufAllocator.calculateNewCapacity, AbstractByteBuf.ensureWritable0,
and HBase 2.6.7 SaslChallengeDecoder / LengthFieldBasedFrameDecoder(MAX,4,4,0,0) framing. Feed: header as one wrapped buffer,
then payload in 64 KiB wrapped chunks; samples taken after each write (as the test does)."""
import sys
MAX = 2**31 - 1; TH = 4 << 20; CHUNK = 65536; CLS = len("javax.security.sasl.SaslException")
def calc(m):
    if m == TH: return TH
    if m > TH:
        n = m // TH * TH
        return MAX if n > MAX - TH else n + TH
    p = 64
    while p < m: p <<= 1
    return p
def row(kind, L, payload, close=True):
    if kind == 'challenge': header = 8; declared = payload
    elif kind == 'error-msg': header = 12 + CLS
    elif kind == 'error-class': header = 8
    elif kind == 'lengthfield': header = 8
    total = header + payload
    cum = None  # dict(cap, size, maxcap, alloc)
    fed = 0; fedAtError = -1; frames = 0; maxFrame = -1; peakCap = 0; peakAlloc = 0; sinkCap = 0; err = '-'
    sizes = [header] + [min(CHUNK, total - header - i) for i in range(0, payload, CHUNK)]
    for n in sizes:
        if cum is None:
            cum = dict(cap=n, size=n, maxcap=n, alloc=False)
        else:
            if n > cum['maxcap'] - cum['size']:
                cum = dict(cap=calc(cum['size'] + n), size=cum['size'] + n, maxcap=MAX, alloc=True)
            else:
                if cum['size'] + n > cum['cap']:
                    cum['cap'] = calc(cum['size'] + n)
                cum['size'] += n
        s = cum['size']; threw = None; consumed = False
        # decode
        if kind == 'challenge':
            if s >= 8:
                if payload > L: threw = 'IOException:Sasl challenge too large(%d), max allowed is %d' % (payload, L)
                elif s >= 8 + payload:
                    frames += 1; maxFrame = max(maxFrame, 4 + payload); sinkCap = max(sinkCap, cum['cap']); consumed = True
        elif kind == 'error-class':
            if s >= 8 and payload > L: threw = 'IOException:Exception class name length too large(%d), max allowed is %d' % (payload, L)
        elif kind == 'error-msg':
            if s >= 4 + 4 + CLS + 4:
                if payload > L: threw = 'IOException:Exception message length too large(%d), max allowed is %d' % (payload, L)
                elif s >= 4 + CLS + payload + 8:
                    threw = 'RemoteException:<120 NUL>...(len=%d)' % payload; consumed = True
        elif kind == 'lengthfield':
            if s >= 8 + payload:
                frames += 1; maxFrame = max(maxFrame, 8 + payload); sinkCap = max(sinkCap, cum['cap']); consumed = True
        if consumed:
            cum = None
        stop = False
        if threw:
            if fedAtError < 0: fedAtError = fed + n; err = threw
            stop = close
        fed += n
        peakCap = max(peakCap, cum['cap'] if cum else 0)
        peakAlloc = max(peakAlloc, cum['cap'] if cum and cum['alloc'] else 0)
        if stop: break
    peakCap = max(peakCap, sinkCap)
    return dict(fed=fed, frames=frames, maxFrame=maxFrame, fedAtError=fedAtError, peakCumCap=peakCap, peakAllocHeap=peakAlloc, err=err)
def readings(L):
    out = []
    for n in [L // 2, L, L + 1, 8 * L, 64 << 20]: out.append(('cap/challenge', n, row('challenge', L, n)))
    out.append(('cap/challenge/no-close', 8 * L, row('challenge', L, 8 * L, close=False)))
    for m in [L // 2, L + 1, 8 * L]: out.append(('cap/error-msg', m, row('error-msg', L, m)))
    out.append(('cap/error-class', L + 1, row('error-class', L, L + 1)))
    for n in [L + 1, 8 * L, 64 << 20]: out.append(('ctl/lengthfield', n, row('lengthfield', L, n)))
    return out
if __name__ == '__main__':
    for L in [int(x) for x in (sys.argv[1:] or ['1048576', '262144', '4194304'])]:
        print('== L=%d' % L)
        for label, n, r in readings(L):
            print('PRED %s limit=%d declared=%d fed=%d frames=%d maxFrame=%d fedAtError=%d peakCumCap=%d peakAllocHeap=%d err=%s' % (
                label, L, n, r['fed'], r['frames'], r['maxFrame'], r['fedAtError'], r['peakCumCap'], r['peakAllocHeap'], r['err']))
