import math
MiB=1<<20
def al(x): return (x+7)//8*8
name_len=3; val=16384-name_len
arr=al(16+val)              # byte[16381]
xattr=24; s=24; ch=al(16+2*name_len)
per_x=arr+xattr+s+ch
lst=16+al(16+4*32)          # RegularImmutableList + Object[32]
feat=24; feats=24; inode=72+al(16+7)+8   # INodeFile + name byte[7] + children/inodeMap slots
R=32*per_x+lst+feat+feats+inode
print("byte[]",arr,"per xattr",per_x,"R per file",R, R/MiB, "files/GiB", (1<<30)/R)
def rc(H):
    # Runtime.maxMemory ~ H - survivor (H/30); capacity = 2^(int(log2(0.0003*mm)+0.5)-3)
    mm=H-H/30; e1=int(math.log2(0.0003*mm)+0.5); return 2**(e1-3)
for name,H in [("2G",2<<30),("4G",4<<30),("8G",8<<30),("16G",16<<30),("def",30*(1<<30))]:
    cap=rc(H); RC=cap*96; E=1*MiB
    lo=[]; up=[]
    for B in (40*MiB,100*MiB):
        lo.append(math.floor((2*H/3-B-E-RC)/(R*1.005 if B==100*MiB else R))+1)
        up.append(math.floor((H-H/30-B-E-RC)/(R*1.005 if B==100*MiB else R))+1)
    print(name, "RCcap",cap,"RC MiB",round(RC/MiB,1),"N_low",lo,"N_up",up, "calls(34/file) up", max(up)*34, "edits GB", round(max(up)*32*16450/1e9,1))
# snapshot arm 256 files
Rs=256*R; H=2<<30
for B in (40*MiB,100*MiB):
    print("AS rounds low", (2*H/3-B)/Rs-1, "up", (H-H/30-B)/Rs-1)
# I1: 512 MiB budget of name+value bytes
print("I1 xattrs accepted", (512*MiB)//16384, "files", (512*MiB)//16384/32)
print("CA retained 64 files MiB", 64*R/MiB)
