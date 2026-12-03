import sys,os,glob,re
C=sys.argv[1]
def rows(a):
    out=[];R=None;flag=None;to=False
    for l in open(f'{C}/{a}-am.log'):
        f=l.split()
        if not f or f[0]=='#': continue
        if f[0] in('R','R_FLAGGED'): R=list(map(int,f[1:])); flag=f[0]; continue
        if f[0]=='TIMEOUT': to=True; continue
        out.append(list(map(int,f)))
    return out,R,flag,to
def syslog(a):
    s=glob.glob(f'{C}/{a}-nmlogs/*/container_*_000001/syslog'); t=open(s[0]).read() if s else ''
    return t
def amall(a):
    t=''
    for p in glob.glob(f'{C}/{a}-nmlogs/*/container_*_000001/*'):
        try: t+=open(p,errors='replace').read()
        except: pass
    return t
def st(a): return open(f'{C}/{a}-appstatus.txt').read()
def stg(a): return open(f'{C}/{a}-staging.txt').read()
res={}
for a in ['B0','A1M','A10M','AN1','S50','S100','PD','PN1']:
    if not os.path.exists(f'{C}/{a}-am.log'): continue
    r,R,flag,to=rows(a); sl=syslog(a); al=amall(a); s=st(a)
    fs=re.search(r'Final-State : (\w+)',s).group(1)
    mx=max(r,key=lambda x:x[5]) if r else None
    res[a]=dict(n=len(r),R=R,flag=flag,timeout=to,final=fs,
        ns=len(re.findall(r'Number of splits = (\d+)',sl)), nsv=re.findall(r'Number of splits = (\d+)',sl),
        sme=len(re.findall(r'Split metadata size exceeded (\d+)',sl)), smev=sorted(set(re.findall(r'Split metadata size exceeded (\d+)',sl))),
        oom=len(re.findall(r'OutOfMemoryError',al)), P=mx[5] if mx else None, Pat=mx[1] if mx else None,
        maxTSMI=max(x[2] for x in r) if r else None, maxMTI=max(x[3] for x in r) if r else None,
        lastMTI=r[-1][3] if r else None, staging=' '.join(l.split()[-1] for l in stg(a).splitlines()))
    print(a,res[a])
H0=res['B0']['R'][5]; print('H0',H0, 'B0 max-over-life', res['B0']['P'])
for a in ['A1M','PD']:
    if a in res: print(a,'P-H0',res[a]['P']-H0)
d={a:res[a]['R'][5]-H0 for a in ['S50','S100','AN1','A10M'] if a in res and res[a]['R']}
print('R-H0',d)
print('ratio 200k/100k', d['AN1']/d['S100'], 'per-map bytes', {a:d[a]/n for a,n in [('S50',50000),('S100',100000),('AN1',200000),('A10M',200000)]})
