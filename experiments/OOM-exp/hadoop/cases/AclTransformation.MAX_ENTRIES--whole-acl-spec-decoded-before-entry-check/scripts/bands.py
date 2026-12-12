import math
MiB=1<<20; GiB=1<<30
PA=1615254608; PU=4125123936; W=134217744
def band(H,P,Bs=(40*MiB,100*MiB)):
    lo=[math.ceil((2*H/3-B)/P) for B in Bs]; up=[math.ceil((H*29/30-B)/P) for B in Bs]
    return min(lo), max(up)
print("P_A=%.3f GiB (%.1f MiB)  P_U=%.3f GiB (%.1f MiB)"%(PA/GiB,PA/MiB,PU/GiB,PU/MiB))
for Hg in (1,2,4,8,16,30.0):
    H=Hg*GiB
    a=band(H,PA); u=band(H,PU)
    print("H=%5.1f GiB  2/3H=%7.0f MiB  H-H/30=%7.0f MiB | A: N* in [%d,%d] (10x P_A=%.1f GiB) | U: N* in [%d,%d]"%(Hg,2*H/3/MiB,H*29/30/MiB,a[0],a[1],10*PA/GiB,u[0],u[1]))
# controls at 2 GiB, N=2
for N in (2,4):
    print("CA N=%d: %.0f MiB + B ; I1 N=%d frames only: %.0f MiB + B"%(N,N*2*W/MiB,N,N*W/MiB))
# I2: 16 MiB frame
n16=(16777216-40-59-5-15)//8; P16=16*1024*1024+16+n16*(48+32+4)+ (16+4*int(n16*1.25))
print("I2: n=%d P_call~%.0f MiB; N=2 -> %.0f MiB"%(n16,P16/MiB,2*P16/MiB))
# single-call fraction of entries decoded at 1 GiB before OOM
for Hg in (1,):
    H=Hg*GiB
    for B in (40*MiB,100*MiB):
        print("1GiB: entries fitting (lower/upper) %.1f M / %.1f M of 16.78 M"%((2*H/3-B-W)/88.3/1e6,(H*29/30-B-W)/88.3/1e6))
