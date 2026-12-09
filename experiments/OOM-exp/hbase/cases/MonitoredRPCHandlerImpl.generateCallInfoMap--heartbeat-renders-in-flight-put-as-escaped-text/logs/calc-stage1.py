# OC-460 / hbase:B11 stage-1 arithmetic: TextFormat escape length and JDK 8 StringBuilder growth.
MASK=(1<<48)-1
class JRandom:
    def __init__(s,seed): s.seed=(seed ^ 0x5DEECE66D) & MASK
    def next(s,bits):
        s.seed=(s.seed*0x5DEECE66D + 0xB) & MASK
        r=s.seed>>(48-bits)
        if r>=1<<31: r-=1<<32
        return r
    def nextBytes(s,n):
        out=bytearray(n); i=0
        while i<n:
            rnd=s.next(32); k=min(n-i,4)
            for _ in range(k):
                out[i]=rnd & 0xff; rnd>>=8; i+=1
        return bytes(out)
SPECIAL={7,8,12,10,13,9,11,0x5c,0x27,0x22}
def esc_len(b):
    n=0
    for x in b:
        if x in SPECIAL: n+=2
        elif 0x20<=x<=0x7e: n+=1
        else: n+=4
    return n
def grow(cap,need):
    nc=(cap<<1)+2
    if nc<need: nc=need
    MAX=2**31-1-8
    if nc<=0 or nc>MAX:
        if need>2**31-1: raise MemoryError
        nc= need if need>MAX else MAX
    return nc
def render(ncells,E,pre=70,post=45,head=180):
    cap=16; ln=0; caps=[]; peak_growth=0
    def app(k):
        nonlocal cap,ln,peak_growth
        if ln+k>cap:
            old=cap; cap=grow(cap,ln+k); caps.append(cap)
            peak_growth=max(peak_growth,old+cap)
        ln+=k
    # small appends of the header (several short pieces)
    for _ in range(head//15): app(15)
    for i in range(ncells):
        for _ in range(pre//14): app(14)
        app(E)
        for _ in range(post//15): app(15)
    return ln,cap,peak_growth
MiB=1<<20
val=JRandom(42).nextBytes(MiB)
e_r=esc_len(val)
print("seed-42 1 MiB value: escaped chars", e_r, "e =", e_r/MiB)
for name,n,E in [("o56 96x1MiB random42",96,e_r),("96x1MiB zero",96,4*MiB),("96x1MiB text 'a'",96,MiB),
                 ("255x1MiB zero",255,4*MiB),("255x1MiB random42",255,e_r),("100x1MiB zero",100,4*MiB),("1x1MiB random",1,e_r),("120x1MiB random",120,e_r),("128x1MiB random",128,e_r)]:
    L,C,pg=render(n,E)
    V=n*MiB
    print(f"{name:24s} V={V/1e6:8.2f}MB L={L/1e6:9.3f}Mchar ({2*L/1e6:8.1f}MB) C={C/1e6:9.3f}Mchar ({2*C/1e6:8.1f}MB) growth-step peak {2*pg/1e6:8.1f}MB toString peak {2*(C+L)/1e6:8.1f}MB = {2*(C+L)/V:5.2f}V")
