#!/usr/bin/env python3
"""Source-derived size of one insert entry and the ByteSlot buffer it leaves (case o23, audit A3).
Entry = varint(len) + ProcedureWALEntry{type=INIT(2), procedure{class_name, proc_id(3-byte varint),
submitted_time=0, state=INITIALIZING, last_update=0, state_message=Any{type_url, value=BytesValue{S bytes}},
executed=false}}. CodedOutputStream (buffer 4096) hands ByteSlot: write(4096), write(T-4096-3) direct, flush write(3).
ByteSlot.ensureCapacity: align to 128; from null -> exact; grow: double if len<=8MiB else +1MiB, or minCapacity if larger."""
import sys
def vlen(n):
    l=1
    while n>=128: n>>=7; l+=1
    return l
def fld(tag_no, payload_len):  # length-delimited field
    return vlen(tag_no<<3)+vlen(payload_len)+payload_len
CLS="org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility$TestProcedure"
URL="type.googleapis.com/google.protobuf.BytesValue"
def align(n): return (n+127)&-128
def grow(buf,minc):
    minc=align(minc)
    if buf==0: return minc
    if minc>buf:
        nc = buf<<1 if buf<=8<<20 else buf+(1<<20)
        return max(nc,minc)
    return buf
def entry(S, pid=1<<20):
    bv = fld(1,S)                       # BytesValue{value}
    anyl = fld(1,len(URL)) + fld(2,bv)  # Any{type_url, value}
    proc = fld(1,len(CLS)) + 1+vlen(pid) + 2 + 2 + 2 + fld(15,anyl) + 3   # class,proc_id,submitted,state,last_update,state_message,executed
    walent = 2 + fld(2,proc)
    return vlen(walent)+walent
for S in [int(a) for a in sys.argv[1:]] or [1<<20, 60<<20, 80<<20]:
    T=entry(S); b=grow(0,4096); b=grow(b,T-3); b2=grow(b,T)
    print(f"S={S} T={T} after2ndWrite={b} final_b={b2} grew_on_tail={b2!=b} reset_drops={b2>64<<20} delete_entry_buf={grow(0,7)}")
