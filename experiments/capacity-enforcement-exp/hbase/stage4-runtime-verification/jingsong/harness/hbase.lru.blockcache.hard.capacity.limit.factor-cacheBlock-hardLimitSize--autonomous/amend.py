#!/usr/bin/env python3
# Writes the stage-4 audit amendments A1-A5 (2026-12-08) into case-amended.md next to the text they change.
# Usage: amend.py <case-amended.md>
import sys
p = sys.argv[1]
s = open(p).read()
R = '/mydata/jingsong-s4-hbase/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize-run1'

A1 = f"""
> **A1 (stage-4 audit, 2026-12-08) — B2a and B3a environment and build, both tiers.** Node `pc99`; run folder `$R` =
> `{R}`. Source: `copy-source.sh pc99:$R/src` (repository `systems/hbase/source/`, `rel/2.6.7`), only the probe class added.
> **No `mvn install` and no full build** (it would overwrite the shared `~/.m2` 2.6.7 artifacts): the unit tier runs online
> `mvn -B -pl hbase-server test -Dtest=TestLruAdaptiveHardLimit -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` in `$R/src` (surefire fork `-Xmx${{surefire.Xmx}} -Xms1000m`, Parallel GC; recorded by
> the probe's `ENV` line). The cluster tier uses a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7`
> at `$R/cluster/hbase` (not a rebuild, not `assembly:single`). JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`), `hadoop` off `PATH`.
> Daemons are started with `hbase-daemon.sh start zookeeper|master|regionserver` and stopped with `hbase master stop
> --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so
> `start-hbase.sh`/`stop-hbase.sh` cannot be used; `jps` is replaced by the pid files and `ps`). `hbase-env.sh`: `HBASE_HEAPSIZE=1g`
> (master, ZooKeeper, PE and shell clients), `HBASE_OPTS=-XX:+UseG1GC` (without it `bin/hbase` adds CMS, which conflicts with
> the RegionServer's G1 flag on JDK 8), `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"` + a GC log. Harness (all files in
> `harness/<stem>/`): `TestLruAdaptiveHardLimit.java`, `unit-run.sh`, `cluster-run.sh`, `jmxread.py`, `analyze.py`, `amend.py`,
> `known-answer/make.py`.
"""

A2 = """
> **A2 (stage-4 audit, 2026-12-08) — B2 unit design: real payload, fixed order, warm-up, heap reading, extra disallow
> evidence.** (i) Each item carries a real `byte[65536]` payload (`heapSize()` stays `align(65,536)`), so the unit tier also
> measures the heap the cache retains; B2d's "real heap not observable" no longer applies. (ii) The arms run in **one** `@Test`,
> in this fixed order: discarded warm-up **W** (mode S, f = 1.0, same workload), S0.5, S1.0, S1.2, S2.0, N0.5, N1.2, N2.0, then
> C1.2 × 10 repetitions (the B2e step-2 list unchanged; one ordered test instead of eight, so that every heap baseline comes after
> the warm-up). (iii) Heap: for every S and N arm, live heap after `System.runFinalization()` + `System.gc()` (× 3, 100 ms
> apart) with the cache referenced, then `shutdown()` (its `NullPointerException` with no eviction thread is caught: the stats
> executor is shut down before it), the cache released, and the same GC reading again; **retained = difference**; a
> `WeakReference` confirms the cache was collected. (iv) Extra observables, per arm: the index of the first refused item and the
> size read before it, the number of admitted inserts that raised `size` by exactly B, which of the 400 keys are cached
> (`containsBlock`), the number of `evict()` calls (a counter in the override; each is an eviction request), and
> `getEvictionCount()` (eviction runs) next to `getEvictedCount()` (evicted blocks, B2f's "evicted"). (v) Mode C payloads are
> allocated before the latch; the threads only call `cacheBlock`.
"""

A3U = """
> **A3 (stage-4 audit, 2026-12-08) — unit tier: every retained copy, exact arithmetic, allowances.** *Copies:* an admitted item
> is retained once: `asReferencedHeapBlock` (`:467-477`) returns the same object (`retain()` default; `Item` is not an
> `HFileBlock`, so no clone), wrapped in one `LruCachedBlock` (`:539`) and one `ConcurrentHashMap` node (`:541`); its
> `BlockCacheKey` is retained, the file-name string is one shared constant. A refused item returns at `:535` before any of this
> and is garbage. Real bytes per cached item ≈ 65,552 (`byte[]`) + item, key, `LruCachedBlock` and map node (≈ 150 B) ≈ B, so
> retained heap ≈ `final` (including the overhead O, which the accounting includes and the map/structures roughly match).
> *Arithmetic (Java float):* A = `(long)floor(10,485,760 × 0.99f)` = 10,380,902; H = `(long)(f × A)` with the product in
> float = 5,190,451 (0.5), 10,380,902 (1.0), 12,457,083 (1.2), 20,761,804 (2.0). Single-threaded, insert i (0-based) is admitted
> iff O + i·B < H, so exactly k = ⌈(H − O)/B⌉ items are admitted, `final` = O + k·B ∈ [H, H + B), failed = 400 − k, the first
> refusal is item k, and the cached keys are exactly items 0 … k − 1. Mode N, f ≥ 1.0 with synchronous eviction: the reading after
> each call is taken after `evict()` ran inside it, so max ≤ A (B2f's A + B kept as the band). Mode C: H ≤ `final` < H + 16·B
> (every insert that adds after `size` first reaches H read `size` before that moment, so at most the 15 other in-flight threads
> add one block each). *Allowances:* operands exact (0); heap ±15 % of `final` + 1 MiB for GC/JIT noise after the warm-up
> (order-7/25 allowance).
"""

A4U = """
> **A4 (stage-4 audit, 2026-12-08) — unit tier frozen bands and verdict words** (applied by `analyze.py unit`; supersedes the
> "≈" values of B2f where they differ, the rows of B2g are unchanged in meaning).
> - **Validity:** surefire `Tests run: 1, Failures: 0, Errors: 0`; `ENV`, `WARMUP done`, `DONE` printed; every arm prints A and
>   H equal to the float arithmetic of A3, B = `align(key.heapSize()) + 65,536 + PER_BLOCK_OVERHEAD`, O = `getOverhead()`, and
>   `getCacheDataBlockPercent()` = 100. A validity miss → **Not confirmed**.
> - **U1** (S0.5, S1.0, S1.2, S2.0): count = k, `final` = O + k·B ∈ [H, H + B), max = `final`; failed = 400 − k, evicted = 0,
>   first refusal at item k with `size` ≥ H, every admitted insert raised `size` by exactly B; cached keys = the first k.
> - **U2:** |final(2.0)/final(0.5) − 4| ≤ 4·B/H(0.5).
> - **U3** (all S and N arms): |retained − final| ≤ 0.15·final + 1 MiB and the cache was collected; retained(2.0) − retained(0.5)
>   ∈ [0.85, 1.15] × (final(2.0) − final(0.5)).
> - **U4:** N0.5 has the same `final`, count and failed as S0.5, evicted = 0 (eviction runs recorded).
> - **U5:** N1.2 and N2.0: failed = 0, max ≤ A + B, `final` ≤ A, evicted > 0; the two arms identical in final, count, failed,
>   evicted and max.
> - **U6:** each C repetition: H ≤ `final` < H + 16·B, count + failed = 400, evicted = 0, `final` = O + count·B. The maximum
>   overshoot and how many repetitions exceed B are recorded (B2g's "overshoot in (B, 16·B)" row is recorded, not required).
> - **Refuted** (B2g refute rows): an S arm's `final` ≥ O + 0.9·400·B (grows with the workload); S1.2 and S2.0 `final` equal (no
>   scaling); a C repetition at or above H + 16·B; retained(2.0) − retained(0.5) < 0.5 × (final(2.0) − final(0.5)) (accounting
>   capped but heap not).
> - **Confirmed — caps:** every band met. Any other miss → **Not confirmed**.
"""

A1B3 = """
> **A1 applies to B3a** (2026-12-08): the build lines above are replaced by the copy of the built distribution, and the
> start/stop lines by `hbase-daemon.sh` (A1). Data under `$R/cluster/data` (`hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`,
> ZooKeeper data dir), logs and pid files under `$R/cluster/out/<arm>/` and `$R/cluster/pids`. Added to `hbase-site.xml`
> (A5): `hbase.wal.provider=filesystem`, `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy`,
> `hbase.regionserver.compaction.enabled=false`, `hbase.hstore.blockingStoreFiles=200`; `log4j2.properties` gets
> `logger.lruadaptive` = TRACE for `org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache` (the reject-branch line `:526-531`
> and the eviction lines). Default ports (the node lock is held for this case and nothing else runs on the node).
"""

A5 = """
> **A5 (stage-4 audit, 2026-12-08) — B3c–B3e runbook, cluster tier.** (i) **Every value is a full restart** of ZooKeeper, master
> and RegionServer (stop all, rewrite `hbase-site.xml`, start all, wait until the RegionServer serves as many regions as after the
> load) on the same loaded table, instead of `hbase-daemon.sh restart regionserver`: same purpose (the key is read only at
> construction; the cache starts empty), and it avoids a single-RegionServer region reassignment. (ii) Load (once, key unset):
> `hbase pe --nomapred --rows=1500000 --valueSize=1000 --blockSize=65536 --presplit=4 sequentialWrite 1`, then `flush 'TestTable'`
> (four regions; splits and compactions off, so the HFiles do not change between arms). (iii) Arms, in this order: **F03**
> (f = 0.3), **F06** (0.6), **F12u** (key absent), **F12s** (1.2 set), **PC200** (1.2 set, `hfile.block.cache.memory.size` =
> 209715200), **BASE** (key absent, scans with `--cacheBlocks=false`). The optional f = 1.0 is not run. (iv) Each arm: JMX reading
> at start (`size` = the overhead OV), JMX sampler every 1 s, scan 1 = `hbase pe --nomapred --rows=1500000 --caching=100
> --cacheBlocks=<true|false> scan 1`, idle 25 s, JMX reading S1, scan 2, idle 25 s, reading S2 (25 s > the 10-s JMX cache plus
> the metrics period), then `jcmd GC.run` × 2, `GC.heap_info` and `GC.class_histogram` (P), then
> `echo "clear_block_cache 'TestTable'" | hbase shell -n`, idle 25 s, reading CLR, the same heap readings (CLR); RegionServer-log
> extracts per scan (number of TRACE reject lines, the hard-limit value they print, the largest `total=` of the eviction lines);
> stop. (v) `jstat` is replaced by the GC log; `VmRSS` is not taken (informational in B3d). (vi) B3e step 5's baseline is the
> BASE arm. Scripted in `cluster-run.sh` (`precheck`, `load`, `arms`).
"""

A3A4C = """
> **A3 (stage-4 audit, 2026-12-08) — cluster tier: copies, exact arithmetic, allowances.** *Copies per cached block:* one block
> buffer (on the local-FS read path an on-heap `ExclusiveMemHFileBlock` retained by `buf.retain()`, or a deep clone of a pooled
> block, `:467-477`: one copy either way), its wrapper objects, the `BlockCacheKey`, one `LruCachedBlock` and one map node. A
> refused block is read and returned to the scanner but not retained once the RPC completes; heap readings are taken with every
> client stopped. Index/bloom blocks count in `blockCacheCount`. *Arithmetic (float, as the code computes it):* M = 419,430,400;
> A = 415,236,096; min = 398,458,880; H(0.3) = 124,570,832; H(0.6) = 249,141,664; H(1.2) = 498,283,328 (= 475.2 MiB, B3f). Control
> M = 209,715,200: A = 207,618,048, min = 199,229,440. *Allowances:* BC = 70,000 B per block (64 KiB block + header + the last
> cell); f = 0.3/0.6 insert sequentially (one scanner, no prefetch, compactions off), so the plateau is in [H, H + 2·BC) (B3f's
> "+2 blocks"); at f = 1.2 the eviction thread's 10-s wake frees down to min whenever `size` > min (`:756-765`, `:1028-1038`), so
> an idle reading is in (min − BC, A + BC]. *Heap observable (replaces B3f's cross-JVM "live heap − L0 ± 10 %" as the banded
> quantity):* D(f) = class-histogram `Total` at the plateau (P) minus `Total` after `clear_block_cache 'TestTable'` (CLR) in the
> **same** RegionServer JVM, which removes the cross-JVM baseline noise (order 25 saw 223 MB between two RegionServer JVMs);
> band 0.85–1.15 × the accounted drop `size(S2) − size(CLR)`, ±15 % for idle churn; the live `LruCachedBlock` count = 
> `blockCacheCount` ± 5. L(f) − L0 against the BASE arm is recorded only.
>
> **A4 (stage-4 audit, 2026-12-08) — cluster tier frozen bands and verdict words** (applied by `analyze.py cluster`).
> - **Validity** (each arm): readings present; `Allocating BlockCache size=400 MB` (PC200: `200 MB`); `LruAdaptiveBlockCache`
>   lines (`BlockCache evicted (MB)`) in the RegionServer log; heap max 2,147,483,648; both scans finished 1,500,000 rows; region
>   count as after the load; ≤ 50 blocks cached at start; ≥ 20,000 misses in scan 1 (not BASE). A miss → **Invalid**.
> - **C1** (F03, F06; S1 and S2): H ≤ `blockCacheSize` < H + 2·BC, evicted blocks = 0; scan 1: failed inserts > 0 and
>   |failed − (misses − inserted)| ≤ 1 % of misses + 50; scan 2: size and count unchanged, |failed − misses| ≤ 1 % + 50; TRACE
>   reject lines present and the hard limit they print = H (± 0.006 MiB, 2-decimal formatting); D(f) and live-block bands of A3.
> - **C1x:** D(0.6) − D(0.3) ∈ [0.85, 1.15] × (size(0.6) − size(0.3)); the plateau ratio is recorded.
> - **C2** (F12u, F12s): S1 and S2 sizes in (min − BC, A + BC]; failed inserts ≤ 10; evicted blocks > 0 in scan 1; the largest
>   sampled `blockCacheSize` and the largest TRACE eviction `total=` < H(1.2); D band. Key unset vs set: both must meet C2.
> - **C3** (PC200): the same with the control's A, min and H; and size(F12u) − size(PC200) ∈ [0.85, 1.15] × (min400 − min200).
> - **C4** (BASE): size − OV ≤ 10 MiB, failed = 0; L0 recorded.
> - **Refuted** (B3g refute rows): F03 or F06 ≥ H + 30·BC; |size(0.6) − size(0.3)| < 0.1·H(0.3); D(0.6) − D(0.3) < 0.5 ×
>   (size(0.6) − size(0.3)) (accounting capped but heap not); F12u/F12s reaching H(1.2). A control (PC200, BASE) that misses its
>   band is inconclusive (**Not confirmed**), never a refutation.
> - **Confirmed — caps:** every band met. Any other miss → **Not confirmed**.
"""

def after(anchor, text):
    global s
    i = s.index(anchor)
    j = s.index('\n', i + len(anchor) - 1) if not anchor.endswith('\n') else i + len(anchor) - 1
    s = s[:j + 1] + text + s[j + 1:]

# A1 + A2 after B2a's JVM options line
after('- JVM options: surefire defaults. The cache holds no real bytes in this tier (items report a size only), so heap is small.\n', A1 + A2)
# A3/A4 unit after the B2f closing sentence
after('In mode S, finalSize is linear in f: finalSize(2.0)/finalSize(0.5) ≈ 4.0 (within 2·B/H).\n', A3U + A4U)
# A1 for B3a after the "Data and log size" bullet of B3a
after('- Data and log size: about 1.6 GB of HFiles plus about 1.6 GB of WAL (cleaned after flush) under `/mydata/<user>/hbase-data`.\n', A1B3)
# A5 after B3e step 6
after("6. `$HB/bin/stop-hbase.sh`. Then `jps`: no HMaster, HRegionServer or HQuorumPeer may remain.\n", A5)
# A3/A4 cluster after B3f key relations
after('Key relations: plateau(0.6)/plateau(0.3) ≈ 2.0, and heap difference L(0.6) − L(0.3) ≈ 119 MiB ± 15%. A second scan does not raise the plateau.\n', A3A4C)
open(p, 'w').write(s)
print('amended', p)
