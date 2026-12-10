#!/usr/bin/env python3
"""Order 82: write case-amended.md = case-as-filed.md + dated audit amendments A1-A9 (2026-12-09), each inserted
at the end of the subsection it changes (before the next **B..** heading)."""
import sys
src = open(sys.argv[1]).read()
AM = {}
AM['**B2d. Observables and instruments.**'] = """
> **A2 (stage-4 audit, 2026-12-09) — responseSize carries the refusal payload; exact per-call instrument added.**
> Each refused action adds a `NameBytesPair` built by `ResponseConverter.buildException` (`ResponseConverter.java:300-305`):
> the class name plus `StringUtils.stringifyException(sizeIOE)`, i.e. the message *and the stack trace* (the exception is
> constructed, so its trace is filled), once per refused action (`RSRpcServices.java:846-851`). So
> `responseSize = admitted cell bytes + pb`, where pb ≤ 1,024 B + 64 B per admitted action + **4,096 B per refused action**
> (allowance from the ≈ 10-frame handler stack). The "< 270 KB" style bounds in B2f would be missed by a correct cap.
> Added instrument (same JVM): a RegionObserver `O82Obs` on table `o82` records, at `preGetOp` of every *admitted* Get, the
> current `RpcCall`'s `getResponseCellSize()`, `getBlockBytesScanned()`, `getResponseExceptionSize()` (the operands the check
> at L823-L827 has just compared with L), and at `postGetOp` the result's `Σ estimatedSerializedSizeOf` (the `addSize`
> increment). Calls are keyed by the `RpcCall` object identity. This gives the exact per-call admitted count and cell bytes
> (the operand at the end of the call). `OnlineLogRecord.getMultiGetsCount()` gives the actions in each request (N_i).
> Heap is not measured in this tier (gap; the cluster tier measures it, A7).
"""
AM['**B2e. Procedure.**'] = """
> **A4 (stage-4 audit, 2026-12-09) — runbook.** Per-case source copy by `copy-source.sh` (environment.md §2), no
> `mvn install` (the 2.6.7 artifacts are in `~/.m2`); run `mvn -B -pl hbase-server test -Dtest=TestO82MultiResponseCap
> -Dhadoop.profile=3.0 -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` **without `-DargLine`** (it would
> replace `${hbase-surefire.argLine}`; module default heap). Tag `LargeTests` (13-min class timeout). Table created with
> `DisabledRegionSplitPolicy` and the coprocessor (A2). A discarded warm-up arm (20 rows, start L) runs before the first arm.
> Before each arm: apply L, wait 3 s, clear the large log, reset the coprocessor records, read the counter; after: wait 3 s.
> The B2h restart control runs as a second Maven invocation of the same class with `-Do82.mode=restart`: L = 1 MiB set before
> `startMiniCluster`, same data, phase M at 1 MiB only, no `onConfigurationChange` (effective L read by reflection).
> Harness: `TestO82MultiResponseCap.java`, `unit-run.sh`, `analyze_unit.py`.
"""
AM['**B2f. Predictions.**'] = """
> **A1, A3, A5 (stage-4 audit, 2026-12-09) — prediction table amended before any reading** (source arithmetic only).
> s = 65,567 B (r-row cell), s_w = 65,568 B (wide cell), N = 400, k = floor(L/s)+1.
> - **A1 (W row):** `get([wide, r0000, r0001])` at 256 KiB takes **2** Multi RPCs, not 3: RPC 1 admits `wide` (operand 0),
>   then refuses r0000/r0001 (4,196,352 B > L); RPC 2 admits both (65,567 ≤ L). Δ counter = **1**; call 1 cell bytes =
>   64 × 65,568 = **4,196,352 B**.
> - **A3 (block clause, phase F):** a Get records **two** data blocks: its own and the next row's, because
>   `seekOrSkipToNextColumn` moves the heap onto the next cell (next block, one cell per 64 KiB block) and the loop calls
>   `heap.recordBlockSize` before `matcher.match` returns DONE (`StoreScanner.java:602-648, 706-723`). With
>   b ∈ [65,564, 65,574] B per block (8 + key 19 + value + tags 0|2 + mvcc 1..9), the block clause admits
>   k_blk = floor(L/(2b))+1 (2 / 8 / 32 at 256 KiB / 1 MiB / 4 MiB), before the cell clause (k = 4 / 16 / 64). Phase F
>   RPC counts are therefore banded as the range [ceil(N/k), ceil(N/k_blk)] (one-block reading allowed); block bytes recorded.
>
> | # | Band (frozen) | Instrument and resolution |
> |---|---|---|
> | U-V | validity: 400 (3 for W) correct results per arm; effective L (reflection) = applied L; every Get inside an RpcCall | test, exact |
> | U-B1 | M and R arms: calls = ceil(N/k): **100 / 25 / 7 / 1** (256 KiB / 1 MiB / 4 MiB / 100 MiB); R (1 MiB, restart): **25** | coprocessor call keys, exact |
> | U-B2 | M and R: admitted per call = k except the last (N − (calls−1)k); max per-call cell bytes in (L − s, L + s] for capped arms (**262,268 / 1,049,072 / 4,196,288 B**), = 400·s = **26,226,800 B** for 100 MiB; every operand read before an admitted Get ≤ L | coprocessor, exact (Σ estimatedSerializedSizeOf) |
> | U-B3 | every arm: Δ `exceptions.multiResponseTooLarge` = calls − 1 | counter, exact |
> | U-B4 | M and R: Multi large-log records = calls; each record's responseSize ∈ [a_i·s, a_i·s + 1,024 + 64·a_i + 4,096·(N_i − a_i)], a_i = min(k, N_i). F: records = calls, responseSize ≤ L + s + 1,024 + 4,096·N_i | large log, exact bytes; pb allowance A2 |
> | U-B5 | F: calls ∈ [ceil(N/k), ceil(N/k_blk)] = [100,200] / [25,50] / [7,13] / [1,1]; max admitted ≤ k; max per-call cell bytes ≤ L + s; operands before every admitted Get ≤ L | coprocessor |
> | U-B6 | W: 2 calls; call 1 admits 1 action with 4,196,352 cell bytes; Δ counter 1; 2 records, first responseSize ∈ [4,196,352, 4,205,632] | coprocessor, large log |
>
> The 100 MiB arm is the positive control (one call carrying the whole 26.2 MB batch). No band is set on heap, timing or the
> WARN log lines (recorded only).
"""
AM['**B2g. Readings.**'] = """
> **A5 (stage-4 audit, 2026-12-09) — verdict mapping (script `analyze_unit.py`, frozen).** **Confirmed — caps**: every band
> U-V…U-B6 passes. **Refuted**: a capped M/R call admits more than one action and carries ≥ 2L cell bytes (coprocessor), or
> every capped M arm shows the control's call count. **Partial** (does not settle): any other band failing or missing.
> The "≥ 2L" refutation row above is read on the *cell* bytes (A2), not on responseSize, which carries the refusal payload.
"""
AM['**B3a. Environment and build.**'] = """
> **A6 (stage-4 audit, 2026-12-09) — environment.** No rebuild: the node's built distribution is copied into the run folder
> (environment.md §4). RS heap **`-Xms4g -Xmx4g`** (not 3g): the uncapped 600-row response grows its buffer to 1024·s
> while the 512·s one is still live (1.61 GB) next to ≈ 0.63 GB of cached blocks, and a 1 GiB humongous array needs 32
> contiguous 32 MiB regions; `HBASE_OPTS="-XX:+UseG1GC"` is set so `bin/hbase` adds no CMS flag. Block cache 0.3 × 4 GiB
> = 1.2 GiB holds the 630 MB. Table `o82` is created with **`DisabledRegionSplitPolicy`** (600 MiB is above the
> SteppingSplitPolicy's first split size for one region, 2 × 128 MiB flush size). `hbase.regionserver.slowlog.ringbuffer.size`
> = **4096** (the 16 MiB C=4 sub-run alone makes up to 1,500 records). The large log is read and cleared from the probe
> (`Admin.getLogEntries(..., "LARGE_LOG", ...)`, `Admin.clearSlowLogResponses`; the API the shell commands call), 3 s after
> each sub-run. The probe sets `hbase.rpc.timeout` 180 s and operation timeout 600 s (so the A7 hold never times out a call).
> `hbase.quota.enabled=false` explicit. Ports default (one case on the node). Harness: `cluster-run.sh`,
> `MultiGetProbe.java`, `Hold.java`, `hold.btm.in`, `analyze_cluster.py`.
"""
AM['**B3b. Knobs.**'] = """
> **A8 (stage-4 audit, 2026-12-09).** The C = 4 sub-run is run only at 16 MiB: at 2 GiB four concurrent uncapped
> responses need ≈ 4 × 1.61 GB transient heap > 4 GiB, so the run could only show an OOM abort (it says nothing more about
> the cap). The optional pool-enabled second pass (B3e step 8) is not run.
"""
AM['**B3d. Observables and instruments.**'] = """
> **A7 (stage-4 audit, 2026-12-09) — memory instrument replaced: held-response live heap.** With G1 and 32 MiB regions every
> cellblock ≥ 16 MiB is humongous and stays in old space until the next GC, so the peak OU of (3) depends on GC timing
> (garbage of earlier chunks), not on the bytes one call holds; a frozen band on it cannot be set from source. Instead the
> RS runs a Byteman agent with one rule (`CallRunner.run AT INVOKE sendResponseIfReady`, after `ServerCall.setResponse` built
> the cellblock and pb buffer, before Netty) that holds the first `Multi` call while a flag file exists (`o82.Hold`). Per
> arm: after the warm-up, `measure-lib live-heap` (full GC + finalization + class histogram) gives the baseline; the probe
> starts `get 600 1 1` with the flag set; when the hold begins, `live-heap` again; then the flag is removed. Reading:
> **Δ `[B` bytes (held − baseline)** = the cellblock array (+ the pb buffer and the refusal `ByteString`s). The cellblock is a
> `ByteBufferOutputStream` from 16 KiB that doubles but takes exactly the needed size when a write is larger
> (`ByteBufferOutputStream.java:92-108`); with writes of 4 + 1,048,603 B per cell its capacity after n cells is
> **cap(n) = s·2^ceil(log2 n)** (`CellBlockBuilder.java:157-200`, `KeyValueCodec.java:58-63`). Resolution: histogram bytes exact;
> allowance −2 MiB / +8 MiB (other live arrays) + 2 × 4,096 B per refused action (pb buffer + ByteStrings).
> Counter (2) is read 12 s after the workload (metrics2 JMX cache 10 s). jstat peaks are not banded; VmHWM, NMT summary and
> the GC log are **recorded only**. Each RS restart rotates its `.out` file, where the hold lines go.
"""
AM['**B3e. Procedure.**'] = """
> **A8 (stage-4 audit, 2026-12-09) — procedure as run (`cluster-run.sh run`).** Start ZK, master, RS at L = 2 GiB; `load 600`
> (puts, flush, major compaction, wait for compaction state NONE). Per arm L ∈ [2 GiB, 100 MiB, 64 MiB, 16 MiB] (the first
> arm uses the running RS; the others write the conf and restart the RS, then wait until r0000 is readable): warm-up
> `get 600 1 1`; start the JMX agent (`measure-lib direct`); VmHWM + NMT (recorded); counter c0 (after 12 s); hold run
> (A7); `get 600 1 5`; `get 200 1 5`; at 16 MiB also `get 600 4 5`; counter c1 (after 12 s); VmHWM + NMT. At 16 MiB: `wide`
> (`get([wide, r0000])`). Online check: restart at 2 GiB, `get 600 1 1`, write 16 MiB, `update_config '<sn>'` in the shell,
> `get 600 1 1`. Stop all, check nothing is left.
"""
AM['**B3f. Predictions.**'] = """
> **A3, A9 (stage-4 audit, 2026-12-09) — cluster prediction amended before any reading.** s = 1,048,607 B, s_w = 1,048,608 B,
> block b ≤ 1,048,614 B; the data is flushed and compacted, so the block clause binds first if a Get records two blocks
> (A3): k_blk = floor(L/(2b))+1 = 8 / 32 / 50 at 16 / 64 / 100 MiB, vs the cell clause k = 16 / 64 / 100. RPCs per get of
> N = 600: **[38, 75] / [10, 19] / [6, 12] / 1**; N = 200: **[13, 25] / [4, 7] / [2, 4] / 1**.
>
> | # | Band (frozen) | Instrument |
> |---|---|---|
> | C-V | load 600 rows, 1 region; RS `/conf` shows L in each arm; every get call returns 600 (200) valid rows | probe, `/conf` |
> | C-B1 | Multi records per sub-run ∈ [calls·ceil(N/k), calls·ceil(N/k_blk)] (ranges above; 2 GiB: exactly 1 per get) | large log |
> | C-B2 | capped arms: every record responseSize ≤ L + s + 1,024 + 4,096·N_i, and max ≥ min(k, k_blk)·s (cap reached); 2 GiB: each record ∈ [N_i·s, N_i·s + 1,024 + 64·N_i] (≈ 629.2 MB for N = 600) | large log |
> | C-B3 | Δ `exceptions.multiResponseTooLarge` (c1 − c0) = Σ (records − get calls) over the arm's sub-runs | RS `/jmx` IPC, exact |
> | C-B4 | held `[B` Δ for the first RPC of `get 600 1 1` ∈ [cap(k_lo) − 2 MiB, cap(k_hi) + 8 MiB + 8,192·(600 − k_lo)]: 16 MiB [6.29, 30.0] MB; 64 MiB [31.5, 80.2] MB; 100 MiB [65.0, 147.1] MB; 2 GiB [1,071.7, 1,082.2] MB | measure-lib live-heap |
> | C-B5 | W at 16 MiB: 2 records; first responseSize ∈ [67,110,912, 67,116,096] (the 64 MiB row in one RPC) | large log |
> | C-B6 | online: 1 record per get before `update_config`, [38, 75] after, RS `/conf` shows 16 MiB | large log, `/conf` |
>
> Peak ΔOU / VmRSS columns of the table above are not banded (A7); VmHWM, NMT and GC logs are recorded only.
"""
AM['**B3g. Readings.**'] = """
> **A9 (stage-4 audit, 2026-12-09) — verdict mapping (script `analyze_cluster.py`, frozen).** **Confirmed — caps**: every
> band C-V…C-B6 passes. **Refuted**: a capped arm's record has a cell part (responseSize − 1,024 − 4,096·N_i) ≥ 2L, or every
> capped arm shows one Multi RPC per get, or every capped arm's held heap is ≥ 50 % of the 2 GiB arm's ("operand capped,
> actual usage not"). **Partial**: anything else failing or missing.
"""
heads = list(AM.keys())
out = src
for h in heads:
    i = out.index(h)
    # end of subsection: next line starting with '**B' or '### ' or '## ' after i
    j = len(out)
    for marker in ('\n**B', '\n### ', '\n## '):
        k = out.find(marker, i + len(h))
        if k != -1:
            j = min(j, k)
    out = out[:j].rstrip('\n') + '\n' + AM[h] + out[j:]
open(sys.argv[2], 'w').write(out)
print('amended', len(heads), 'subsections')
