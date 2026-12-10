#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A6 (2026-12-10, before any run-1 reading) into case-amended.md.
Each block is inserted directly before the heading of the section that follows the text it amends.
usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

A1 = """
> **A1 (stage-4 audit, 2026-12-10, before any run-1 reading) — B2a/B2e runbook.** `mvn install` from a case copy is
> not allowed on the stage-4 nodes, and one JVM for all knob values carries one arm's leftovers into the next. The unit
> tier therefore runs the B2e test body as a main class, `MslabMaxAllocProbe` (stage-4 harness), in package
> `org.apache.hadoop.hbase.regionserver`, compiled into the per-case copy's `hbase-server` test classes with
> `mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0` plus `dependency:build-classpath` (Maven online, no
> install, no `-am`). **One JVM per arm**, `java -Xms1g -Xmx1g` (Parallel GC, the JDK 8 default), each with a fresh
> `ChunkCreator` initialized exactly as in B2e (no pool). Arms (tag knob N flush): `K262144 262144 1000`,
> `K102432 102432 1000`, `K102431 102431 1000`, `K4096 4096 1000`, `KOFF off 1000`, `K4194304 4194304 1000`,
> `N500 262144 500`, `N2000 262144 2000`, `PC 4096 1000 33554432` (A3), then B2e step 4's repeat of the five knob arms
> (`R262144`, `R102432`, `R102431`, `R4096`, `ROFF`; recorded only). Cells, sizes and the add path are those of B2c/B2e.
"""

A2 = """
> **A2 (2026-12-10, before any run-1 reading) — B2d instruments.** `MemoryMXBean` used-heap after `System.gc()` counts
> TLABs/eden and objects pending finalization (stage-4 lessons of orders 3, 16, 26). Live heap is read instead with the
> shared measurement library: `jvm.py live-heap <own pid>` = `jcmd GC.class_histogram` **Total** after `GC.run` +
> `GC.run_finalization` (reachable bytes after a full GC; two readings of one state differ by ≤ 2 KB), with instance counts
> of `OnheapChunk`, `NoTagByteBufferChunkKeyValue`, `KeyValue` and `[B` (recorded). Readings: `base` (after a discarded
> warm-up arm — same knob, 40 cells, snapshot + clear, dropped — and a discarded first reading `base0`), `held` (after
> the fill), `flushed` (after `snapshot()` + `clearSnapshot()`). The configuration, the measured memstore and its
> sizing are static fields, so they are reachable at every reading. **Change to B2e:** the filed code sets `ms = null`
> before the after-flush reading, which measures a dropped memstore, not a flush; the probe keeps the memstore
> reachable after `snapshot()` + `clearSnapshot()`. The route is also read as the class of a stored cell (`cellClass`,
> recorded): `NoTagByteBufferChunkKeyValue` (MSLAB) or `KeyValue` (deep clone, `ByteBufferKeyValue.java:318-324`).
"""

A3 = """
> **A3 (2026-12-10, before any run-1 reading) — B2f/B2g/B2h: retained copies, exact bands, positive control, verdict
> mapping.** *Retained copies traced* (pinned source): MSLAB route — each chunk is one `byte[2,097,152]`
> (`OnheapChunk.allocateDataBuffer` → `ByteBuffer.allocate`, `OnheapChunk.java:39-44`) = 2,097,168 B with its array
> header, plus per chunk an `OnheapChunk`, a `HeapByteBuffer`, a `chunkIdMap` entry and an MSLAB `chunks` set entry
> (< 300 B); per cell a `NoTagByteBufferChunkKeyValue` (32 B, `MemStoreLABImpl.java:237-257`) and its `CellSet` skip-list
> node(s). Bypass route — per cell one `byte[102,432]` (102,448 B) and one `KeyValue` (32 B) from `deepClone`
> (`AbstractMemStore.java:168-170, 207-212`), plus the skip-list node(s). The input cell is not retained (only the copy
> enters the `CellSet`). No pool, so a released chunk is garbage. The pre-freeze instcheck (N = 300, `run1/prefreeze/unit/`)
> measured 95 B (MSLAB) and 81 B (bypass) per cell above the arrays, as traced.
> *Frozen bands* (Δ = reading − `base`; S = 102,432; chunks(N) = ⌈N/20⌉). Instrument allowance −512 KiB / +1 MiB on
> every absolute heap band (histogram jitter ≤ 2 KB, per-cell objects ≤ 100 KB at N = 1000, JVM-internal growth).
> CORE (needed by the claim): `dataSize` = N·S and `rejected` = 0 in every arm (else **Refuted**);
> `labChunks` = chunks(N) at 262144, 102432 and in the N sweep (0 at 262144 → **Invalid**); `labChunks` = 0 at 102431
> and 4096 (the check fired; else **Not confirmed**); ratio Δheld(bypass or off) / Δheld(MSLAB) for every pair of
> 102431/4096/off against 262144/102432 within [0.93, 1.02] (predicted 0.977; < 0.93 → **Refuted**, > 1.02 →
> **Partial**); positive controls: N sweep Δheld(N500)/Δheld(K262144) ∈ [0.475, 0.525] and Δheld(N2000)/Δheld(K262144) ∈
> [1.90, 2.10]; after snapshot + clear Δ ≤ 5 MiB in every arm; **PC** (maxAlloc 4096, emulated flush): flushes ∈ [2, 4]
> (predicted 3: the accounted heap per cell is 102,520 B, so a flush follows every 328 cells) and Δheld ≤ 32 MiB + 1 MiB
> (predicted 16 cells ≈ 1.6 MB); a failed control → **Not confirmed**.
> SIDE (a miss makes the tier **Partial**): S = 102,432; `mappedDelta` = `labChunks` (0 on bypass); `labChunks` = −1 (no LAB)
> at `off`; Δheld = chunks(N)·2,097,168 (MSLAB) or N·102,448 (bypass/off) within the allowance; `heapSizeAcct` within ±1 %
> of K262144. RECORDED only: the 4194304 arm (filed prediction: `IllegalArgumentException`; the instcheck shows it arrives
> wrapped in `UnsupportedOperationException` by `ReflectionUtils.instantiateWithCustomCtor`, root cause the IAE of
> `MemStoreLABImpl.java:105-106`), the repeat sweep, class counts. Missing core reading → **Not confirmed**.
> *PC (new):* the filed unit tier has no control where a cap binds. The probe applies HRegion's flush comparison
> (`heapSize + offHeapSize > flushSize`, `HRegion.java:5225-5227`) with flushSize = 32 MiB after each add and then runs
> `snapshot()` + `clearSnapshot()`, as a flush does once the HFile is written. The same workload and instruments must then
> show memstore heap bounded near the flush size.
> The mapping is applied by the frozen script `analyze_unit.py` (precedence Invalid > Refuted > Not confirmed > Partial >
> Confirmed). B2g's rows keep their meaning; this note fixes their thresholds.
"""

A4 = """
> **A4 (2026-12-10, before any run-1 reading) — B3a/B3e runbook.** Builds from a case copy are not installed on these
> nodes, and `start-hbase.sh` needs ssh to localhost, which fails there. The cluster tier uses a per-case copy of the
> node's setup distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, the same `rel/2.6.7` build) and starts ZooKeeper,
> master and RegionServer with `hbase-daemon.sh` (stop: `hbase-daemon.sh stop` per daemon and `jvm.py wait-exit` on the
> JVM pid). Per arm: fresh conf and data under `<run>/cluster/<mode>/<arm>/` (site file: distributed, tmp/root/ZK dirs,
> quorum localhost, stream capability off, the knob; for the PC also `hbase.hregion.memstore.flush.size=33554432`);
> `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g"` (as filed; CMS from `bin/hbase`) plus a GC log, master 1 GiB, ZooKeeper
> 512 MiB. Arms: `K262144`, `K102452`, `K102451`, `K4096` (1000 rows), `PC` (4096 + 32 MiB flush, 1000 rows).
> Table set-up: `t0` (warm-up) and `TestTable`, both with family `info0` and `DisabledRegionSplitPolicy`; PE is run
> with `--table=… --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` (without it PE's
> `checkTable` deletes and recreates a pre-created table whose split policy differs, `PerformanceEvaluation.java:354-437`,
> which would make the baseline region a different one). **Warm-up** (lesson of order 7): PE writes 60 rows of the same
> size into `t0`, created with `CONFIGURATION => {'hbase.hregion.memstore.mslab.enabled' => 'false'}`, then `flush 't0'`,
> 20 s, then the baseline. MSLAB is off for `t0` because a warm-up through the MSLAB would leave free chunks in the
> pool (`chunkpool.maxsize` 1.0) that the measured load would take instead of new ones, hiding the route in the
> `OnheapChunk` count. Steps: B (baseline) → `hbase pe --nomapred --valueSize=102400 --rows=1000 --presplit=0
> --table=TestTable --splitPolicy=… sequentialWrite 1` with a 90 s 1 s-poll window → N1 → `flush 'TestTable'`, 30 s → F
> → stop. Script `cluster-run.sh`.
"""

A5 = """
> **A5 (2026-12-10, before any run-1 reading) — B3d instruments.** Live heap and chunk count: `jvm.py live-heap <RS pid>`
> (histogram Total after `GC.run` + `GC.run_finalization`, TLAB-free) with instance counts of `OnheapChunk`,
> `NoTagByteBufferChunkKeyValue`, `NoTagsKeyValue`, `KeyValue`, `[B` (replaces `GC.run` + `GC.heap_info` and the grep). Memstore
> accounting: `memStoreSize`, `memStoreHeapSize`, `memStoreOffHeapSize` by `jvm.py jmx` (attach) at B, N1 (≥ 35 s after
> PE ends: the 90 s poll window plus 5 s) and F; `memStoreSize` is the sum of the stores' `dataSize`
> (`MetricsRegionServerWrapperImpl.java:962`) and is refreshed every few seconds, so the readings are taken quiesced. The
> first `jmx` call is made during the warm-up, before B (starts the local JMX agent). The 1 s `memStoreSize` poll during
> the load is **recorded only**: the gauge steps every ~5–10 s, so the filed "1 s peak < 64 MiB" is not resolvable and is
> not a band. Flush counts: RS log lines `Finished flush of … for <encoded region> in` (`HRegion.java:3099`), per region.
> The RS `/conf` value of the knob is saved per arm. At the server the cell is S = 102,452 B (B3c); the instcheck read
> Δ`memStoreSize` = 200 × 102,452 for 200 rows. Server cells arrive as `NoTagsByteBufferKeyValue` over the direct Netty
> request buffer (`NettyServerRpcConnection.java:87`, `KeyValueCodec.java:93-97`), so the server takes `copyBBECellInto`,
> the target line 152.
"""

A6 = """
> **A6 (2026-12-10, before any run-1 reading) — B3f/B3g: retained copies, exact bands, verdict mapping.** *Retained
> copies traced:* MSLAB route — 50 pool chunks (`byte[2,097,152]` each, 2,097,168 B; `ChunkCreator.java:360-382`), per cell a
> `NoTagByteBufferChunkKeyValue` and skip-list node(s). Bypass route — per cell one `byte[102,452]` (102,472 B aligned) and
> one `NoTagsKeyValue` (`NoTagsByteBufferKeyValue.java:54-60`). Not retained after the call: the request buffer (direct,
> Netty pool; released after the call), the WAL entry (`RingBufferTruck.unloadAppend` nulls its reference,
> `RingBufferTruck.java:69-74`; `WrapperAsyncFSOutput.flush` swaps its buffer, `:108-115`). *Frozen bands* (Δ = N1 − B;
> 1000 rows). CORE: RS `/conf` value = the arm's knob; PE finished 1000 rows and did not recreate the table; RS alive;
> 0 TestTable flushes at B and, in the knob arms, during the load (a flush there → **Not confirmed**, B3g row 6);
> Δ`memStoreSize` = 102,452,000 ± 1 % in every knob arm (lower → **Refuted**); Δ`OnheapChunk` at 262144 ∈ [48, 51]
> (predicted 50; ≤ 1 → **Invalid**); Δ`OnheapChunk` at 102451 and 4096 ∈ [−1, +1] (else the check did not fire →
> **Not confirmed**); ratio ΔLive(102451 or 4096) / ΔLive(262144 or 102452) for every pair within [0.93, 1.03]
> (predicted 0.977; < 0.93 → **Refuted**; > 1.03 → **Partial**); puts that fail only in the bypass arms → **Refuted**.
> PC (4096, flush 32 MiB): ≥ 2 TestTable flushes during the load, Δ`memStoreSize` < 40 MiB, ΔLive < 45 MiB (as filed;
> a miss → **Not confirmed**). SIDE (a miss → **Partial**): Δ`OnheapChunk` at 102452 ∈ [48, 51] (the boundary; S at the
> server); ΔLive = 50 × 2,097,168 = 104,858,400 (MSLAB) or 1000 × 102,472 = 102,472,000 (bypass) within [−2 MiB, +6 MiB]
> (RS allowance: histogram resolution, per-cell objects ≈ 0.1 MB, background objects of a live RegionServer; the
> instcheck at 200 rows read the arrays + {IC_OVER}); Δ`OnheapChunk` of the PC ∈ [−1, +1]. RECORDED only: the after-flush
> readings F (filed B3f: pool retention keeps ≈ 100 MiB on the MSLAB route; not part of the claim, B3g last row),
> the 1 s poll, class counts. The mapping is applied by the frozen script `analyze_cluster.py` (precedence Invalid >
> Refuted > Not confirmed > Partial > Confirmed).
"""


def ins(text, anchor, block):
    i = text.index(anchor)
    return text[:i] + block.lstrip('\n') + '\n' + text[i:]


def main():
    src, dst = sys.argv[1], sys.argv[2]
    over = sys.argv[3] if len(sys.argv) > 3 else 'n/a'
    t = open(src).read()
    t = ins(t, '**B2b. Knobs.**', A1)
    t = ins(t, '**B2e. Procedure.**', A2)
    t = ins(t, '### B3. Cluster tier', A3)
    t = ins(t, '**B3b. Knobs.**', A4)
    t = ins(t, '**B3e. Procedure**', A5)
    t = ins(t, '**B4. Risks and cleanup.**', A6.replace('{IC_OVER}', over))
    open(dst, 'w').write(t)


if __name__ == '__main__':
    main()
