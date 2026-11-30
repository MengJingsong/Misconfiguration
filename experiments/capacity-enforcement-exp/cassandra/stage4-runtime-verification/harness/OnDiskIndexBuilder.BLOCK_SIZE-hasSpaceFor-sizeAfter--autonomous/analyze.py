import csv, sys
d = {}
for f in ('run1/probe-B4096.csv', 'run1/probe-B8192.csv'):
    for r in csv.reader(open(f)):
        if r[0] in ('run',) or r[0] == 'C1': continue
        d[(r[0], int(r[1]))] = dict(zip('run,B,L,N,k_first,F_max,F_min_nonfinal,data_blocks,ptr_blocks,levels,block_buf_bytes,est_bytes,deep_bytes,file_bytes'.split(','), r))
g = lambda k, B, c: int(d[(k, B)][c])
pred = {('R1',4096):(163,4079,62,1,8192,2360000,1.27e6),('R2',4096):(163,4084,614,2,12288,23600000,12.60e6),
 ('R3',4096):(163,4084,6135,2,12288,236000000,125.85e6),('R4',4096):(55,4036,1819,2,12288,28400000,22.5e6),
 ('R5',4096):(15,3979,6667,4,20480,47600000,56.6e6),('R6',4096):(4,4040,2500,6,28672,12200000,23.9e6),
 ('R2',8192):(327,8179,306,1,16384,23600000,12.54e6),('R3',8192):(327,8188,3059,2,24576,236000000,125.4e6)}
cols = ['k_first','F_max','data_blocks','levels','block_buf_bytes','est_bytes']
for k,p in pred.items():
    obs = [g(*k,c) for c in cols]; fb = g(*k,'file_bytes')
    ok = obs == list(p[:6]); dev = (fb-p[6])/p[6]*100
    print(f"{k[0]} B={k[1]}: exact cols {'MATCH' if ok else 'DIFF '+str(obs)+' vs '+str(p[:6])}; file {fb} vs {p[6]:.0f} ({dev:+.2f}%, within 1%: {abs(dev)<=1}); F_min_nonfinal {g(*k,'F_min_nonfinal')} (>= {k[1]-15-int(d[k]['L'])}: {g(*k,'F_min_nonfinal')>=k[1]-15-int(d[k]['L'])}); F_max<=B-3: {g(*k,'F_max')<=k[1]-3}")
print("deep R3/R2 =", g('R3',4096,'deep_bytes')/g('R2',4096,'deep_bytes'))
print("file R3/R2 =", g('R3',4096,'file_bytes')/g('R2',4096,'file_bytes'))
for r in ('R2','R3'):
    print(r, "deep 8192/4096 - 1 = %+.3f%%" % ((g(r,8192,'deep_bytes')/g(r,4096,'deep_bytes')-1)*100),
          "file 8192/4096 - 1 = %+.3f%%" % ((g(r,8192,'file_bytes')/g(r,4096,'file_bytes')-1)*100))
print("max block_buf_bytes =", max(int(v['block_buf_bytes']) for v in d.values()), "(28 KiB = 28672)")
print("C1 maxDeep / (deep R2/22.5) =", 1775168/(g('R2',4096,'deep_bytes')/22.5))
print("deep/est per run:", {f"{k[0]}/{k[1]}": round(int(v['deep_bytes'])/int(v['est_bytes']),3) for k,v in d.items()})
si = {l.split()[0]: int(l.split()[1].split('=')[1]) for l in open('run1/inst1-si.txt') if not l.startswith('before')}
print("cluster SI:", si); print("t16m/t16 =", si['t16m']/si['t16']); print("t16 vs 12.6e6: %+.2f%%" % ((si['t16']/12.6e6-1)*100), "t256 vs 56.6e6: %+.2f%%" % ((si['t256']/56.6e6-1)*100), "t16m vs 125.9e6: %+.2f%%" % ((si['t16m']/125.9e6-1)*100))
print("t16m - R3 file =", si['t16m']-g('R3',4096,'file_bytes'), "bytes over 3 extra SSTables (limit 3*30KiB=92160)")
print("cluster = unit: t16==R2", si['t16']==g('R2',4096,'file_bytes'), "t256==R5", si['t256']==g('R5',4096,'file_bytes'), "pc_def==pc_cap==R2", si['pc_def']==si['pc_cap']==g('R2',4096,'file_bytes'))
