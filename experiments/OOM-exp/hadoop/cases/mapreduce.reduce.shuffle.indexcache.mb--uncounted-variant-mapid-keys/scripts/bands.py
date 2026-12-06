# k bands for OC-183 (B8) -- JDK 8, compressed oops, Parallel GC NewRatio=2, SurvivorRatio=8
MiB=1<<20; GiB=1<<30
cap=10*MiB; ncap=cap//24
def e(L): # bytes per entry: char[L] + String + non-key objects (stage-4 layout 249 B)
    ch=16+2*L; ch=(ch+7)//8*8
    return ch+24+249
line=lambda L: 4+10+5+22+9+5+L+15+9
print("N_cap",ncap,"(x24 =",ncap*24,")")
for L in (4000,80,37):
    print("L",L,"e",e(L),"line",line(L),"U_cap",ncap*e(L), "%.3f GiB"%(ncap*e(L)/GiB), "U/C %.1f"%(ncap*e(L)/cap))
E=e(4000)
for name,H in (("1G",1*GiB),("2G",2*GiB),("3G",3*GiB),("3.5G",int(3.5*GiB)),("4G",4*GiB),("def30G",30*GiB)):
    lo=[int((2*H/3-B*MiB)//E)+1 for B in (100,40)]
    up=[int((H-H/30-B*MiB)//E)+1 for B in (100,40)]
    print(name,"k_low",lo,"k_up",up,"cap",ncap, "plateau live %.2f-%.2f GiB of %.2f"%((ncap*E+40*MiB)/GiB,(ncap*E+100*MiB)/GiB,H/GiB))
# I1: charged bytes per entry with the patch
ch=24+2*4000+288; print("I1 entries",cap//ch,"U %.1f MB"%(cap//ch*E/1e6))
print("I1 victim short-key entries", cap//(24+2*37+288))
print("I3 (1 MiB) entries",MiB//24,"U %.0f MB"%(MiB//24*E/1e6))
print("CB plateau U %.1f MB"%(ncap*e(80)/1e6))
