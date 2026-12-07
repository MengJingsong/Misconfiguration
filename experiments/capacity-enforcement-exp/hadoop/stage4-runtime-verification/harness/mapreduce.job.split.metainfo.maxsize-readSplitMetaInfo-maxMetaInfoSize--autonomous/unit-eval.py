import sys,re,statistics as st
lines=[l.strip() for l in open(sys.argv[1])]
cases={}; files={}
for l in lines:
    if l.startswith('FILE'):
        d=dict(kv.split('=') for kv in l.split()[1:]); files[int(d['N'])]=int(d['len'])
    if l.startswith('CASE'):
        m=re.match(r'CASE N=(\d+) len=(\d+) L=(-?\d+) rep=(\d+) thrown=(\S+) msg=(.*) infos=(-?\d+) alloc=(\d+) retainedHisto=(-?\d+) dTSMI=(-?\d+) retainedBytes=(-?\d+)',l)
        N,ln,L,rep=map(int,m.group(1,2,3,4))
        cases.setdefault((N,L),[]).append(dict(thrown=m.group(5),msg=m.group(6).strip(),infos=int(m.group(7)),alloc=int(m.group(8)),rh=int(m.group(9)),dt=int(m.group(10)),rb=int(m.group(11))))
med=lambda xs:st.median(xs)
ok={}
print('N len L role thrown infos alloc_med alloc/N rh_med rh/N dTSMI rb_med')
for N in sorted(files):
    ln=files[N]
    for L in [ln-1,ln,ln+1,10000000,0,-1,ln//2]:
        r=cases[(N,L)]; role='rej' if L in (ln-1,ln//2) else 'acc'
        a=med([x['alloc'] for x in r]); rh=med([x['rh'] for x in r]); dt=sorted(set(x['dt'] for x in r)); rb=med([x['rb'] for x in r])
        th=sorted(set(x['thrown'] for x in r)); inf=sorted(set(x['infos'] for x in r))
        print(N,ln,L,role,th,inf,a,round(a/N,1),rh,round(rh/N,1),dt,rb)
        if role=='rej':
            u1=all(x['thrown']=='java.io.IOException' and x['msg'].startswith('Split metadata size exceeded %d. Aborting job'%L) for x in r) and a<1048576
            ok.setdefault('U1',[]).append(u1)
        else:
            ok.setdefault('U2',[]).append(all(x['thrown']=='none' and x['infos']==N for x in r))
            ok.setdefault('U3',[]).append(a>=76*N)
            ok.setdefault('U4',[]).append(rh>=60*N and all(x['dt']==N for x in r))
            if L==0: ok.setdefault('L0throws',[]).append(any(x['thrown']!='none' for x in r))
A={N:med([x['alloc'] for x in cases[(N,-1)]]) for N in files}; H={N:med([x['rh'] for x in cases[(N,-1)]]) for N in files}
r1=A[100000]/A[10000]; r2=A[200000]/A[100000]; h1=H[100000]/H[10000]; h2=H[200000]/H[100000]
print('U5 alloc ratios %.3f %.3f  histo ratios %.3f %.3f'%(r1,r2,h1,h2))
ok['U5']=[8<=r1<=12,1.6<=r2<=2.4,8<=h1<=12,1.6<=h2<=2.4]
b=[l for l in lines if l.startswith('BYPASS')]
ba=med([int(re.search(r'alloc=(\d+)',l).group(1)) for l in b])
ok['U6']=[all('eof=true' in l for l in b) and ba>=200000000]
print('bypass alloc median',ba)
for k,v in ok.items(): print(k,'holds' if all(v) else 'FAILS',v if not all(v) else '')
