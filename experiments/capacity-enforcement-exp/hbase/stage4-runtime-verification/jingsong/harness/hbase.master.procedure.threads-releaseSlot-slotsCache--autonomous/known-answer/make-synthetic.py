#!/usr/bin/env python3
"""Synthetic slot-readings.txt for the checker's known-answer test (no measured data). Arg: good|bad"""
import sys
MiB=1<<20; b=1048832; bad = sys.argv[1]=="bad"
print("mvn echo: grep SLOTREADING phase=afterWorkload retained=1 (an echoed command line, must be ignored)")
print("SLOTREADING ENV java=1.8.0_514 maxHeap=3221225472 gcs=PS_Scavenge;PS_MarkSweep; args=[-Xmx3g]")
def line(lab,n,m,gated,rounds=3,S=MiB,ret=None,cs=None,nul=0,big=None,maxb=b,mb=None,gq=None,cag=None,hd=None,ss=None):
    print(f"SLOTREADING {lab} phase=afterStart numSlots={n} M={m} S={S} gated={str(gated).lower()} cacheSize={n} retained=0")
    cs = max(n,m) if cs is None else cs
    ret = (m*b if m>n else min(n,2*m)*b) if ret is None else ret
    big = m if big is None else big
    mb = min(m,n) if mb is None else mb
    hd = ret+300000 if hd is None else hd
    ss = 2*m*rounds if ss is None else ss
    gq = str(m) if gated else "na"; cag = ",".join([str(max(0,n-m))]*rounds) if gated else "na"
    hw=500*MiB+ret
    print(f"SLOTREADING {lab} phase=afterWorkload numSlots={n} M={m} S={S} rounds={rounds} gated={str(gated).lower()} errors=0 gateQueuedMin={gq} cacheAtGate={cag} cacheSize={cs} cacheSizeAfterStop={cs} retained={ret} nullSlots={nul} bigSlots={big} maxBuf={maxb} bufLens={{128=3,{b}={big}}} maxSyncBatch={mb} nBatches=99 batchesOverN=0 sumSynced={ss} heapWith={hw} heapStopped={hw-100000} heapGone={hw-hd} heapDelta={hd}")
line("warmup-g",4,16,True,1); line("warmup-n",4,16,False,1)
for g in (True,False):
    for n in (4,16,64):
        for m in (1,4,16,64,128):
            lab=("g" if g else "n")+f"-n{n}-m{m}"
            if bad and lab=="g-n16-m128": line(lab,n,m,g,cs=16,ret=16*b,big=16)      # capped: must MISS G3,G4,G5
            elif bad and lab=="n-n4-m64": line(lab,n,m,g,cs=4)                       # natural did not grow: MISS N3
            elif bad and lab=="g-n4-m4": line(lab,n,m,g,hd=4*b+20*MiB)              # heap off: MISS G6
            elif bad and lab=="g-n64-m128": line(lab,n,m,g,mb=65)                   # batch > N: MISS G7
            else: line(lab,n,m,g)
line("reset60",4,1,False,1,S=60*MiB,ret=62914816+128,nul=2,maxb=62914816,mb=1,ss=2)
line("reset80",4,1,False,1,S=80*MiB,ret=(83886336 if bad else 128),nul=(2 if bad else 3),maxb=128,mb=1,ss=2,hd=(83886336 if bad else 0))
