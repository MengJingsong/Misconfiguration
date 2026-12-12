# OC-127 stage-1 arithmetic (JDK 8, compressed oops, 12-byte header, 8-byte alignment). Pure calculation.
MiB=1<<20; GiB=1<<30
LMAX=134217728
def al(x): return (x+7)//8*8
def growth(n):
    c=0; prev=0
    while c<n:
        prev=c; m=max(c+(c>>1), c+1) if c>0 else 1
        c=m
    return prev,c
def varint_len(v):
    l=1
    while v>=128: v>>=7; l+=1
    return l
# frame overhead: RpcRequestHeaderProto (rpcKind 2, rpcOp 2, callId<=5+1, clientId 18, retryCount -1: 1+10) delimited
rpchdr=2+2+6+18+11; rpchdr+=varint_len(rpchdr)
proto="org.apache.hadoop.hdfs.protocol.ClientProtocol"
rh=(2+len("setAcl"))+(2+len(proto))+2; rh+=varint_len(rh)
src="/user/mallory"; srcf=2+len(src)
def frame(n, eb):
    body=srcf+n*eb
    return rpchdr+rh+varint_len(body)+body
def nmax(eb):
    n=(LMAX-rpchdr-rh-5-srcf)//eb
    while frame(n+1,eb)<=LMAX: n+=1
    while frame(n,eb)>LMAX: n-=1
    return n
print("overhead rpchdr=%d rh=%d srcfield=%d"%(rpchdr,rh,srcf))
PROTO=48; ACLE=32
UFS=16+48+40   # UnknownFieldSet + TreeMap + TreeMap.Entry
FLD=32+24+24+24 # Field + ArrayList(copy) + Object[1] + UnmodifiableRandomAccessList
for name,eb,extra in (("A (valid, 8 B)",8,0),("U (valid + 1 unknown varint, 10 B)",10,UFS+FLD)):
    for n in (nmax(eb), 16_777_000 if eb==8 else 13_421_000):
        cold,c=growth(n)
        fr=al(16+frame(n,eb))
        steady=fr + n*(PROTO+extra) + al(16+4*c) + n*ACLE + al(16+4*n)
        parse_peak=fr + cold*(PROTO+extra) + al(16+4*cold) + al(16+4*c)  # at the last growth copy
        print("%s n=%d frame=%d B  list cap=%d (prev %d)  per-entry=%.1f B  P_call=%d B = %.1f MiB = %.3f GiB  amp=%.1fx  parse-peak=%.1f MiB"%(
            name,n,frame(n,eb),c,cold,(steady-fr)/n,steady,steady/MiB,steady/GiB,steady/frame(n,eb),parse_peak/MiB))
