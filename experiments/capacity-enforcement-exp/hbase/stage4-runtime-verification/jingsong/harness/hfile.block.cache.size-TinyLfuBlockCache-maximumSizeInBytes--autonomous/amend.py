#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A5 (2026-12-08) into case-amended.md, each next to the text it changes.
Usage: amend.py <case-amended.md> (run once, on the untouched copy of the filed case file)."""
import sys
p = sys.argv[1]
s = open(p).read()
R = '/mydata/jingsong-s4-hbase/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes-run1'
HN = '`../../../stage4-runtime-verification/jingsong/harness/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous/`'

A1 = f"""> **A1 (stage-4 audit, 2026-12-08) — environment, build and commands, both tiers (replaces the build and start/stop
> commands of B2a, B3a, B3e steps 2 and 5, and B4's `jps`; no prediction changes).** Node `pc99`, run folder
> `R={R}`, harness {HN}.
> - **Unit:** the source copy is `copy-source.sh pc99:$R/src` (the pinned `rel/2.6.7`), with only the probe class added.
>   No `mvn install` and no full build (it would overwrite the shared `~/.m2` 2.6.7 artifacts): the run is
>   `mvn -B -pl hbase-server test -Dtest=TestTinyLfuCapBound -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m -DfailIfNoTests=false`
>   (online), then the same for `TestTinyLfuBlockCache` (B2e step 4), from `unit-run.sh run`. The surefire fork's JVM is
>   `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag → Parallel GC on JDK 8); the test prints its GC, heap max and
>   arguments (`ENV` line).
> - **Cluster:** no build; the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, 2026-12-07) is copied to
>   `$R/cluster/hbase` and run with `HBASE_CONF_DIR=$R/cluster/conf`, logs and pids under `$R/cluster/`. `hbase-env.sh`:
>   `HBASE_HEAPSIZE=1G`, `HBASE_MANAGES_ZK=true`, **`HBASE_OPTS=-XX:+UseG1GC`** (when `HBASE_OPTS` is unset, `bin/hbase` adds CMS
>   on JDK 8, which conflicts with the RegionServer's G1), `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"` plus a GC log.
>   `hbase-site.xml` as B3a plus `hbase.wal.provider=filesystem` and the keys of A5. Daemons start with
>   `hbase-daemon.sh start zookeeper|master|regionserver` and stop with `hbase master stop --shutDownCluster` and
>   `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so `start-hbase.sh` /
>   `stop-hbase.sh` do not work in this mode). Leftover check: `ps -eo user,pid,comm | awk '$3=="java"'` (not `jps`) and no
>   listener on 2181/16000/16010/16020/16030. `JAVA_HOME` = JDK 8, `hadoop` off `PATH`. All from `cluster-run.sh`.
"""

A2 = """> **A2 (stage-4 audit, 2026-12-08) — unit procedure (replaces B2e step 1's three `@Test` methods and B2d's heap
> instrument; the arms, knobs and workload of B2b/B2c are unchanged).** `TestTinyLfuCapBound` has **one** ordered `@Test`
> (`capBound`), because JUnit 5 does not order separate methods. It runs, in this order: a **discarded warm-up arm** (M = 8 MiB,
> commonPool, the same workload) and then `A8F, A8S, A32F, A32S, A128F, A128S` (Test A: M = 8/32/128 MiB × commonPool (F) /
> `Runnable::run` (S), constructor `(M, 65536, 16 MiB, executor)`), `B002, B005, B010` (Test B, `BlockCacheFactory.createBlockCache`
> with `hfile.block.cache.policy=TinyLFU`, f = 0.02/0.05/0.10), `P` (f = 0.10 + `hfile.block.cache.memory.size=67108864`) and
> `CTRL` (the B2h under-cap control: M = 32 MiB, commonPool, n = floor(0.5·M/w) inserts, no phase 2).
> - Per arm: heap reading H0; create the cache (heap max read before and after); insert one block, `cleanUp()`, w =
>   `getCurrentSize()`; phase 1 = N = ceil(4·M/w) inserts in all (the w block included), keeping the last floor(N/4) keys;
>   phase 2 = `getBlock(key, true, false, true)` (and `release()`) on a random 25 % of those keys, then floor(N/4) new inserts; a
>   `SAMPLE` line every 256 inserts (no `cleanUp`). End: `cleanUp()`, then wait for commonPool quiescence and until
>   evictions + blockCount = inserts (≤ 10 s; the removal listener that counts evictions runs on the executor); `READING` line.
> - **Heap instrument:** live heap = the `Total` of the JVM's own `GC.class_histogram` (the `DiagnosticCommand` MBean's
>   `gcClassHistogram`, a forced full GC), each preceded by commonPool quiescence and 2 × (`System.runFinalization()`,
>   `System.gc()`). It is TLAB-free; `MemoryMXBean` used after `System.gc()` counts the reading thread's TLAB (orders 16, 26) and is
>   not used. H0 before the cache is created; H1 after the final reading with the cache alive and every test reference to blocks
>   and keys dropped; H2 after `shutdown()` and dropping the cache (recorded). heapΔ = H1 − H0. The `[B` row is recorded too.
> - The assertions (i)–(v) of B2e are **not** asserted inside the test; `analyze.py unit` applies them (A3) to the printed lines,
>   so a missed band does not stop the later arms. The test fails only on an exception.
"""

A3U = """> **A3 (stage-4 audit, 2026-12-08) — unit bands, retained copies and allowances (replaces the "≈" values of the table above
> with exact bands; no row of B2g changes meaning).** *Retained copies counted from source:* a generated block is a base-class
> `HFileBlock` (`isSharedMem()` = true), so `cacheBlock` deep-clones it (`asReferencedHeapBlock`, `TinyLfuBlockCache.java:215-224`;
> `HFileBlock.deepCloneOnHeap`, `:2214-2218`): exactly **one** retained 65,536-B array per cached entry, plus the clone object, its
> `SingleByteBuff` and `HeapByteBuffer`; the weight w (= `heapSize()`, `HFileBlock.java:719-727`) counts these, and also the
> `HFileContext`, which the clone shares with the (garbage) original — a small over-count. Not counted by w: the
> `BlockCacheKey` and its 20-character hfile-name `String` (≈ 100 B), the Caffeine node (≈ 40–56 B) and the hash-map node and slot
> (≈ 36 B), i.e. ≈ 0.3 % of w. The generated original's array is garbage after `cacheBlock`; an evicted clone is garbage once its
> removal notification has run (quiescence before every reading). Cache-wide structures: the hash table pre-sized to
> ceil(1.2·M/65,536), the frequency sketch (sized to the entry count, lazily at half full), the read and write buffers (write
> buffer ≤ 128 × 32 = 4,096 references on this 32-core node), `CacheStats` and the stats thread: < 0.5 MiB together. So the real
> heap is the accounted size within about ±1 %. *Instrument allowance:* ±1 MiB absolute on heapΔ (two histogram readings after
> the warm-up arm, no TLAB effect). *Operand reading:* `getCurrentSize()` = `policy.weightedSize()`, which Caffeine 2.8.1 reads
> under its eviction lock, and maintenance adds pending weights and evicts in the same locked pass, so a sampled `currentSize`
> is expected ≤ M with **both** executors; a transient overshoot exists only as entries still in the write buffer, visible as
> blockCount × w > M (recorded, U-I1, not banded). *Bands* (`analyze.py unit`; kinds V/R/B/C/I as A4):
> - (i) `size()` = M exactly: A arms M; B arms `(long)(heapMax × f)` in float arithmetic (`MemorySizeUtil.java:318-327`) from the
>   heap max read just before or just after creation (Parallel GC's adaptive sizing can move `getMax()`); P 67,108,864 and not
>   f × heap. [B]
> - (ii) after `cleanUp()`, currentSize ≤ size(). [R — the B2g "claim wrong" row]
> - (iii) currentSize ≥ size() − 2w and ≥ 0.9 × size(). [B — B2g "cap binds lower"]
> - (iv) evictions > 0 and evictions = inserts − blockCount ± 1 % (every insert beyond the cap is an eviction; candidates
>   rejected by the TinyLFU admission are evictions too). [B]
> - mid-run: with `Runnable::run` every sample ≤ size() [B]; with commonPool the max sample ≤ 1.05 × size() is **recorded** (B2g:
>   an overshoot there is a recorded bound, not a verdict) [I].
> - (v) heapΔ ∈ [0.90 × currentSize − 1 MiB, 1.10 × size() + 1 MiB]; heapΔ > 1.2 × size() + 1 MiB is the B2g row "the weigher
>   undercounts real heap" [R]; any other miss [B].
> - scaling: Test A currentSize 8 : 32 : 128 MiB = 1 : 4 : 16 ± 2 % per executor (128/8 < 2 → "does not change with the key" [R],
>   else [B]); heapΔ(128)/heapΔ(32) ∈ [3.4, 4.6] [B]; Test B currentSize / (f × heap max) ∈ [0.98, 1.0001] per f and
>   currentSize(0.10)/currentSize(0.02) ≥ 2 (else [R]).
> - CTRL: currentSize = n·w exactly, evictions = 0, blockCount = n, heapΔ ∈ [0.9·currentSize − 1 MiB, 1.1·currentSize + 1 MiB]. [C]
> - validity [V]: surefire `Tests run: 1, Failures: 0, Errors: 0`; `ENV`, `WARMUP done`, `DONE`; all 11 arms; 65,536 < w ≤ 66,560;
>   inserts = N + floor(N/4) with N·w ≥ 4·size() (CTRL: n·w ≤ size()/2). The upstream `TestTinyLfuBlockCache` is a recorded
>   sanity check [I].
"""

A4U = """> **A4 (stage-4 audit, 2026-12-08) — verdict words (both tiers).** A failed validity check [V] → **Invalid run**; else a failed
> refute row [R] → **Refuted**; else a failed control [C] or band [B] → **Not confirmed** (never Refuted); all met →
> **Confirmed — caps**. [I] checks are recorded and never change the verdict.
"""

A5 = """> **A5 (stage-4 audit, 2026-12-08) — cluster runbook (B3c–B3e; the knob values, data volume and read workload are unchanged).**
> - Load once at f = 0.40 with `hbase pe --nomapred --presplit=4 --rows=1000000 --valueSize=1000 sequentialWrite 4`, then
>   `flush` and **`major_compact 'TestTable'`** until `compaction_state` is NONE with one HFile per region; tables use
>   **`DisabledRegionSplitPolicy`** (site key `hbase.regionserver.region.split.policy`) and the read arms run with
>   **`hbase.regionserver.compaction.enabled=false`**, so every arm reads the same 4 HFiles (checked before start and after stop).
> - Each f is a **full restart** of ZooKeeper, master and RegionServer (not RS only; equivalent for the cache, which starts empty
>   either way, and every arm's teardown is checked). Arm order 0.1, 0.2, 0.4.
> - Per arm: regions online (JMX `regionCount` = 6: the 4 `TestTable` regions plus `hbase:meta` and `hbase:namespace`, order 28);
>   `Allocating BlockCache` line; `rs-status` cache class; baseline `scan 4` with `--cacheBlocks=false`; **30 s** idle; JMX b0 and
>   heap L0; cached `scan 4` (`--rows=1000000`), then `randomRead 4` (`--rows=250000`); **30 s** idle; JMX S1 and heap L1;
>   **60 s** idle; JMX S2 and heap L2 (B3e step 5). JMX is sampled **every 1 s** from b0 to S2 (values cached ≤ 10 s, orders 10–12).
> - Heap reading = `jcmd <rs> GC.run` twice, then `jcmd <rs> GC.class_histogram`: its `Total` (live heap, TLAB-free) and its `[B`
>   row; `jstat -gc` is recorded only (orders 14, 26).
> - PE `randomRead` with `--rows=250000` and 4 clients draws rows from [0, 1,000,000) (PE's total rows = rows × clients), about a
>   quarter of the table; it supplies re-references only, as filed. The optional LRU comparison and the optional
>   `hfile.block.cache.memory.size` arm are not run (precedence is covered by the unit tier's arm P).
"""

A3C = """> **A3 (stage-4 audit, 2026-12-08) — cluster bands, retained copies and allowances (replaces the "≈" values above with exact
> bands; no row of B3g changes meaning).** C(f) = `(long)(heapMax × f)` in float = **429,496,736 / 858,993,472 / 1,717,986,944 B**
> for heap max 4,294,967,296. *Retained copies counted from source:* each cached block is **one** heap copy — a deep clone of a
> block read into a pooled off-heap buffer (`SharedMemHFileBlock`), or the retained heap block itself when it was read on heap
> (`ExclusiveMemHFileBlock`) — never both; the pooled buffer goes back to the off-heap pool, outside the heap. The weight
> counts the object, the aligned buffer and the reader's `HFileContext` (shared by all blocks of a file, counted per block: an
> over-count of ≈ 0.3 %); uncounted per entry are the `BlockCacheKey` (the hfile name is shared), the Caffeine node and the
> hash-map node (≈ 150 B ≈ 0.2 %). Index and bloom blocks are cached even with `cacheBlocks=false`, so they are in b0 and L0.
> At the S/L readings no RPC holds a block (PE exited, ≥ 30 s idle) and the removal notifications have run, so
> L − L0 ≈ S − b0 within ≈ ±0.5 %. Other heap after L0: memstore 0 (read-only, checked in JMX), RPC buffers off-heap. *Allowance:*
> L0 is taken after a 4.2 GB scan in the same JVM, past start-up garbage; idle churn and fresh-JVM drift (≤ 18 MB seen in
> orders 2/7) fit inside the filed band [0.90 C, 1.08 C], which leaves ≥ 30 MB on each side at f = 0.1. *Limit reached:* a full
> pass is ≈ 4,000,000 rows / 63 rows per 64 KiB block (KeyValue ≈ 1,053 B) ≈ 63,500 data blocks, so the scan alone evicts
> ≈ 57,000 / 50,600 / 37,700 blocks at 0.1 / 0.2 / 0.4 before the random reads add more; the filed E thresholds stay.
> *Operand reading:* `blockCacheSize` = `weightedSize()`, read under Caffeine's eviction lock, so it is expected never above C;
> `blockCacheCount` (Caffeine's mapping count) and bytes per block are recorded, not banded. *Bands* (`analyze.py cluster`):
> - validity [V]: heap max 4,294,967,296; `regionCount` 6 in every reading; `Allocating BlockCache` line; `TinyLfuBlockCache` on
>   `rs-status` and exactly one `TinyLfuBlockCache` and no other block-cache class in the L0 histogram; 4 HFiles of the load's
>   total before start and after stop; each PE client finished 1,000,000 rows (scans) or 250,000 rows (random reads).
> - size() = size + free = C(f) [B — B3g "derivation wrong"]; E(f) > 50,000 / 45,000 / 35,000 [B — "never reached the cap"].
> - S1, S2 ≤ C [R]; S1, S2 ≥ 0.97 C [B]; no two consecutive 1-s samples above C [R]; max sample ≤ 1.05 C [B]; |S2 − S1| ≤ 140,000 B [B].
> - L1 − L0 and L2 − L0 ∈ [0.90 C, 1.08 C]; above 1.2 C [R]; else [B]. `[B` row growth L1 − L0 ∈ [0.90 C, 1.08 C] [B].
> - slope (ΔL(0.4) − ΔL(0.1)) / (C(0.4) − C(0.1)) ∈ [0.9, 1.1] (B3f "1.29 GB ± 10 %"); ΔL(0.4)/ΔL(0.1) < 1.5 → "does not change
>   with f" [R]; S1 ratio 1 : 2 : 4 ± 3 % (S1(0.4)/S1(0.1) < 1.5 → [R]).
> - control [C]: after the `cacheBlocks=false` scan b0 < 0.05 C and evictions = 0.
> Verdict words as A4.
"""

def ins_before(s, anchor, text):
    assert s.count(anchor) == 1, anchor
    return s.replace(anchor, text + '\n' + anchor)

s = ins_before(s, '**B2b. Knobs.**', A1)
s = ins_before(s, '**B2f. Predictions.**', A2)
s = ins_before(s, '**B2g. Readings.**', A3U)
s = ins_before(s, '**B2h. Controls.**', A4U)
s = ins_before(s, '**B3b. Knobs.**', '> **A1 (2026-12-08)** applies here: see the A1 block after B2a (distribution copy, `hbase-env.sh`, start/stop commands).\n')
s = ins_before(s, '**B3f. Predictions.**', A5)
s = ins_before(s, '**B3g. Readings.**', A3C)
s = ins_before(s, '**B3h. Controls.**', '> **A4 (2026-12-08)** verdict words apply to B3g as well (see after B2g).\n')
s = s.replace('| Session / date | autonomous agent, 2026-12-07 |',
              '| Session / date | autonomous agent, 2026-12-07; stage-4 audit amendments A1–A5 dated 2026-12-08 |')
open(p, 'w').write(s)
print('ok')
