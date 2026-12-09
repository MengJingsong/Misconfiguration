import re,sys,datetime,glob
# usage: stw.py <run dir> <T_MULTI ms> ; prints STW seconds per window after T_MULTI and first time a 60-s window >= 90 %
R,t0=sys.argv[1],int(sys.argv[2])/1000
f=max(glob.glob(R+'/logs/gc-rs-pid*.log'),key=lambda p:__import__('os').path.getsize(p))
ev=[]
for l in open(f):
    m=re.match(r'(\S+): [\d.]+: Total time for which application threads were stopped: ([\d.]+) seconds',l)
    if m:
        end=datetime.datetime.strptime(m.group(1),'%Y-%m-%dT%H:%M:%S.%f%z').timestamp(); d=float(m.group(2)); ev.append((end-d-t0,end-t0))
def stw(a,b): return sum(max(0,min(e,b)-max(s,a)) for s,e in ev)
first=None
for a in range(0,1200):
    if stw(a,a+60)>=54: first=a; break
print(f, 'STW 0-1200: %.0f s; 60-1200: %.0f s (%.1f%%); first 60-s window >=90%% starts +%s s'%(stw(0,1200),stw(60,1200),100*stw(60,1200)/1140,first))
for a in (0,60,120,180,240,300,600,900):
    print(' +%d..+%d: %.1f s'%(a,a+60,stw(a,a+60)))
