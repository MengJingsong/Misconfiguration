# Per-heap arithmetic for B10 (JDK 8 Parallel GC defaults: NewRatio=2, InitialSurvivorRatio=8).
MiB=1<<20; GiB=1<<30
E=24*((2**31-1-8)//24)         # largest planted index payload (file length E+8 <= 2^31-1)
F1=24*(GiB//24)                # "1 GiB" planted payload
print("E =",E,"file length",E+8,"partitions",E//24, "obj",E+16)
print("F1=",F1,"obj",F1+16)
CAP=10*MiB
B_lo,B_hi=40*MiB,120*MiB       # NM live baseline (stage 4 measured ~40 MB live after jobs)
for H_g in (0.5,1,2,3,3.5,4,8,16,30):
    H=int(H_g*GiB); young=H//3; old=H-young; eden_lo=young*6//8; eden_hi=young*10//12
    def fits(obj,free): return free//obj
    nB_lo=fits(E+16,old-B_hi)+fits(E+16,eden_lo); nB_hi=fits(E+16,old-B_lo)+fits(E+16,eden_hi)
    nf_lo=fits(F1+16,old-B_hi)+fits(F1+16,eden_lo); nf_hi=fits(F1+16,old-B_lo)+fits(F1+16,eden_hi)
    surv=2*(young//8)
    print(f"H={H_g:>4} GiB old={old/MiB:7.0f} eden={eden_lo/MiB:6.0f}-{eden_hi/MiB:6.0f} MiB | T1 2GiB fits? {'yes' if old-B_lo>=E+16 or eden_hi>=E+16 else 'no'} | n_fit(1GiB)={nf_lo}-{nf_hi} | n_B={nB_lo}-{nB_hi}",
          " | residual after n_B (GiB): "+", ".join(f"{n}:{(H-B_hi-surv-n*(E+16))/GiB:.2f}" for n in range(nB_lo,nB_hi+1)))
# Legit route: in flight W x 24P
for W in (64,80):
    for P in (100_000,250_000,500_000,1_000_000):
        print(f"W={W} P={P}: per load {24*P/MiB:.2f} MiB, W loads {W*24*P/MiB:.0f} MiB")
room=lambda c: -c+CAP
c=3072+E-2**32
print("window room after 1 B with u0=3072:",room(c),"=",room(c)/GiB,"GiB")
