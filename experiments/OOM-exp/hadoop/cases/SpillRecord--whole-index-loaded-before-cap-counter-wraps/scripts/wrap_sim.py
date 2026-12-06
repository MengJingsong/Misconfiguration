# Simulates IndexCache.readIndexFileToCache counter arithmetic (IndexCache.java:130-134, 178-186)
# with Java int (32-bit) wrap. Sequential loads only.
import sys
CAP = 10*1024*1024
def w(x):
    x &= 0xffffffff
    return x - (1<<32) if x >= (1<<31) else x
def run(pre, big, nbig, label):
    q=[]; c=0; log=[]
    def load(s, tag):
        nonlocal c
        q.append((tag,s)); c = w(c+s)
        ev=[]
        if c > CAP:
            while c > CAP:
                if not q: ev.append('NoSuchElement'); break
                t,sz=q.pop(0); c=w(c-sz); ev.append(t)
        return ev
    for i,s in enumerate(pre): load(s,'L%d'%i)
    for k in range(1,nbig+1):
        ev=load(big,'B%d'%k)
        bigs=[t for t,_ in q if t.startswith('B')]
        retained=sum(s for t,s in q)
        log.append((k,c,len(bigs),retained/2**30,ev[:4]))
    print(label)
    for r in log: print('  k=%d counter=%d bigRetained=%d retainedGiB=%.2f evicted=%s'%r)
E=2147483616  # max planted index: partitions 89,478,484 x 24
run([], E, 4, 'empty cache before (u0=0)')
run([24], E, 4, 'one P=1 entry (u0=24)')
run([48], E, 6, 'one P=2 entry (u0=48)')
run([24]*436906, E, 16, 'cache full of P=1 entries (u0=10,485,744)')
run([48]*218453, E, 16, 'cache full of P=2 entries')
