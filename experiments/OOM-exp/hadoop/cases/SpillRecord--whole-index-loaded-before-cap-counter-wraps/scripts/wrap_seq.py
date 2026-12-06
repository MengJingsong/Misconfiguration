# IndexCache counter (int32) + FIFO eviction, sequential loads (IndexCache.java:130-134,178-186)
CAP=10*1024*1024; E=2147483616; M=64*1024*1024
def w(x):
    x&=0xffffffff; return x-(1<<32) if x>=(1<<31) else x
def sim(seq,label):
    q=[];c=0;out=[]
    for tag,s in seq:
        q.append((tag,s)); c=w(c+s); ev=[]
        while c>CAP:
            if not q: ev.append('EMPTY->NoSuchElementException'); break
            t,z=q.pop(0); c=w(c-z); ev.append(t)
        out.append((tag,c,sum(z for _,z in q)/2**30,ev))
    print(label)
    for tag,c,r,ev in out:
        if tag.startswith('L') and not ev: continue
        print('  %-4s counter=%11d retained=%6.2f GiB evicted=%s'%(tag,c,r,ev))
legit=[('L%d'%i,768) for i in range(1,5)]
for nb in (1,2,3,9):
    seq=legit+[('B%d'%i,E) for i in range(1,nb+1)]+[('M%d'%i,M) for i in range(1,40)]
    sim(seq,'u0=3072, %d big then 39 x 64MiB'%nb)
