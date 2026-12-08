#!/usr/bin/env python3
"""Writes the audit amendments A1-A6 (2026-12-08, stage-4 order 29) into case-amended.md next to the text they change."""
import sys
p = sys.argv[1]
s = open(p).read()

def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + '\n\n' + text.strip('\n') + '\n', 1)

A1 = r"""
> **A1 (2026-12-08, stage-4 audit, order 29; runbook B2a/B2e).** Run on node `pc75` in
> `$RUN=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3-run1`. The source copy is made with the
> repository's `copy-source.sh pc75:$RUN/src` (not `rsync ~/hbase-2.6.7`). **No `mvn install`** (B2a "Build" and B2e step 2
> are dropped): the node's `~/.m2` already holds every `org.apache.hbase:*:2.6.7` artifact, and installing from a case copy
> would overwrite the shared ones. The test class (harness `TestLruMaxBlockSizeCap.java`) is copied into the copy, checked with
> `mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0`, then run once with
> `mvn -B -pl hbase-server test -Dtest=TestLruMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (Maven online; surefire defaults `-Xmx2200m -Xms1000m`, Parallel GC; harness `unit-run.sh precheck|run`). The run is read
> from the surefire counts (`Tests run / Failures / Errors`), not from Maven's exit code. B2e step 6 is replaced by the
> trim at the end of the case.
"""
A2 = r"""
> **A2 (2026-12-08, stage-4 audit; B2c, direct disallow evidence).** With ≤ 14 failed inserts per fresh cache, part 1 can
> never reach the 50th failure that logs line 400's WARN, so its only disallow evidence is the shared `failedInserts`
> counter (also bumped by the hard-limit path). **Part 1b** is added: a fresh cache as in part 1 with K = 1,048,576, and 50
> blocks of payload P = 1 MiB + 4096 (keys `BlockCacheKey("wp1b-1MiB", i)`, i = 0..49). Prediction: 0 cached, `failedInserts`
> 50, `blockCount` 0, size unchanged, and exactly one `Trying to cache too large a block wp1b-1MiB @ 49 is <h> which is larger
> than 1048576` line (the 50th failure); this is the only WARN of the whole test (no other arm reaches 50 failures).
> Control: the same 50 blocks at K unset → 50 cached, 0 failed.
"""
A3 = r"""
> **A3 (2026-12-08, stage-4 audit; B2d, B2e step 5, B2f, B2g).**
> 1. **Real heap in the unit tier.** B2d leaves heap to B3; the audit adds a TLAB-free retained-heap reading per part-1
>    arm so that this tier also measures the resource: live heap = `Total` of `jcmd <own pid> GC.class_histogram` (live
>    objects; a full GC), taken after `System.runFinalization()` + `System.gc()` twice, right after the empty cache is built
>    (`live0`) and after the arm's inserts and `getBlock` checks (`live1`); `dLive = live1 − live0`. A **discarded warm-up
>    arm** (K unset, first three payloads) runs first. Instrument check before the freeze: a retained 50 MiB `byte[]` read
>    +52,428,816 B exactly and 672 B after it was dropped (`instcheck-hist.txt`).
> 2. **Retained copies counted.** A test block is a plain `HFileBlock` (`isSharedMem()` true, HFileBlock.java:733-735), so an
>    admitted block is deep-cloned onto the heap (`asReferencedHeapBlock`, LruBlockCache.java:364-372): the cache keeps one
>    array of P + 33 B plus a few hundred bytes of objects per entry, i.e. about its accounted size e = align(key) + h +
>    `PER_BLOCK_OVERHEAD`; the offered block is built inside a helper and becomes garbage. A rejected block keeps nothing.
>    The map table (≈ 32 KiB) is allocated on the first put. ThreadMXBean allocated bytes are recorded (secondary).
> 3. **The test asserts nothing** (B2e step 5 is replaced): it prints the B2d CSV line per insert (`O29-INS`, with e added),
>    one `O29-ARM` summary per arm, `O29-P1B` and `O29-P2` lines; the harness `analyze.py` applies the bands below, so that
>    every reading is recorded even if one contradicts the prediction. `shutdown()` dereferences the null eviction thread
>    (LruBlockCache.java:1198); the NPE is caught and logged.
> 4. **Exact bands (replace the "≈" of B2f).** CLAIM bands, for each part-1 arm K ∈ {unset = 16,777,216; 1 MiB; 4 MiB;
>    64 MiB}: (a) per insert `accepted == (h ≤ K)`; (b) per insert size delta = e with e − h ∈ [100, 500] if accepted, 0 if
>    rejected; (c) `failedInserts` = #(h > K) = 14 / 10 / 4 / 0 for 1 MiB / 4 MiB / unset / 64 MiB; (d) accepted blocks =
>    `blockCount` = 2 / 6 / 12 / 16; (e) largest retained entry ≤ K and equal to the largest accepted h; (f) size − overhead
>    = Σ e of the accepted blocks; (g) `dLive` ∈ [Σe − 2 MiB, Σe + 6 MiB] (allowance: the map table, a log event and one
>    stray array; Σe ≈ 1.0 / 13.0 / 67.0 / 165 MiB); (h) dLive(64 MiB) − dLive(1 MiB) ≥ 150 MiB; part 1b as A2; part 2:
>    K unset → `failedInserts` 0, `evictedCount` 1, one eviction run, block absent, size after = size before (the block is
>    admitted, which takes `size` above the hard limit, and the inline eviction — eviction thread off — removes it before
>    `cacheBlock` returns, so the transient 12 MiB overshoot itself is not observable); K = 4 MiB → `failedInserts` 1,
>    `evictedCount` 0, no eviction run, size unchanged. VALID bands: surefire 1 test, 0 failures/errors; h − P ∈ [33, 1024];
>    16 inserts per arm; `evictedCount` 0 and no eviction run in part 1; part-1b control 50 cached; part 2's h above the hard
>    limit. Secondary (no band): allocated bytes, shutdown lines.
> 5. **B2g verdict words.** Row 1 (all CLAIM and VALID bands hold) → **Confirmed — caps**. Rows 2, 3, 4 and part 2 under K = 4
>    MiB (a block with h > K admitted or growing `size`; default ≠ 16 MiB; the key changes nothing) → **Refuted — does not
>    cap**; a rejecting arm whose `dLive` grows by the rejected blocks' bytes (≥ Σe + 100 MiB at K = 1 MiB) → **Refuted**
>    (counter capped, heap not). Row 5 (control admits nothing, or a VALID band fails) → **Invalid**. Row 6 and any other
>    CLAIM band missed while no Refuted pattern holds → **Partial** (does not settle the effect, tier rule of 2026-12-07).
"""
A5 = r"""
> **A4 (2026-12-08, stage-4 audit; runbook B3a, B3e, B4).** No build (B3a "Build from a local copy" and the `tar` step are
> dropped): the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with `-Dhadoop.profile=3.0`) is
> copied to `$RUN/cluster/hbase`, with its own conf dir `$RUN/cluster/conf` (`HBASE_CONF_DIR`), logs per run, pids in
> `$RUN/cluster/pids`. `hbase-env.sh` gets `HBASE_HEAPSIZE=1g`, `HBASE_MANAGES_ZK=true` and **`HBASE_OPTS="-XX:+UseG1GC"`**: on
> JDK 8 `bin/hbase` sets `-XX:+UseConcMarkSweepGC` whenever `HBASE_OPTS` is empty (bin/hbase:158-170), and CMS plus the
> `-XX:+UseG1GC` of `HBASE_REGIONSERVER_OPTS` would stop the JVM. `HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g -XX:+UseG1GC"` plus a
> GC log. `hbase-site.xml` holds B3a's keys plus `hbase.zookeeper.property.clientPort=22181`, master 26000/26010, regionserver
> 26020/26030 (B4's port rule applied up front; `hbase.tmp.dir`, the rootdir and the ZK dir under `$RUN/cluster/data`).
> `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: each daemon is started with
> `hbase-daemon.sh start zookeeper|master|regionserver`, and stopped with `hbase master stop --shutDownCluster`, a wait on
> the RegionServer and master **JVM pids**, then `hbase-daemon.sh stop zookeeper`; `jps` checks are replaced by
> `ps -eo user,pid,comm | awk '$3=="java"'` and a port check. Harness: `cluster-run.sh precheck|instcheck|load|run R1|R2|R3|PC`.
> Instrument check before the freeze on a throw-away table `ic` with knob 2,097,152 (not a run value).
"""
A6 = r"""
> **A5 (2026-12-08, stage-4 audit; B3c, B3e).** (1) The table is created with
> `{SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}` so it stays one region (≈ 196 MiB of
> data is close to the 256 MiB first split size of the default SteppingSplitPolicy). (2) After `major_compact` the load waits
> until the family directory holds one HFile and `compaction_state` is `NONE`, then records `hbase hfile -m -h` and the
> per-DATA-block `uncompressedSizeWithoutHeader` U_i (this listing, taken before R1, gives N_total = #data blocks, the
> tail, and D = Σ (U_i + 33) used by A6). (3) B3e step 4.2's "1-row `get`" is dropped: a get reads one full data block
> before S0 (cached in R2/R3, a failed insert in R1) and would shift every Δ; the regions are awaited by the RegionServer's
> JMX `regionCount` instead, then 35 s. (4) Every wait before a JMX sample is 35 s (B3d's 10 s is shorter than the 10 s JMX
> cache plus the 5 s wrapper period). Arithmetic check (section A3 step 6): a cell is 102,428 B of KeyValue plus a 2-byte
> tags length and a 1–3 byte mvcc vlong, so a block closes at 41 cells (≈ 4,199,7xx B ≥ 4,194,304): 48 full blocks and a
> 32-cell tail (≈ 3.28 MB), N_total = 49, D ≈ 195.4 MiB. Each block's heapSize is U + 33 + a few hundred bytes (no checksum
> bytes: `bufWithoutChecksum`, HFileBlock.java:719-727), so full blocks lie in (4,194,304, 4,718,592) and the tail below
> 4,194,304.
"""
A7 = r"""
> **A6 (2026-12-08, stage-4 audit; B3d, B3f, B3g).**
> 1. **Instruments.** Live heap = the **whole** `jcmd <RS pid> GC.class_histogram` output (a full GC, live objects; JDK 8
>    `jcmd`), `[B` row and `Total` line; never cut with `head`. A discarded histogram W0 is taken 20 s before S0 (the first
>    histogram of a fresh RegionServer carried ≈ 10 MB more `[B` than a later one in the instrument check). `jstat -gc` after
>    `GC.run` is recorded as secondary only. JMX as B3d, 35 s after each scan. Policy check per run: one
>    `LruBlockCache.EvictionThread`, no AdaptiveLRU/BucketCache thread, `/conf` servlet values (policy, cache size, knob,
>    `hbase.bucketcache.ioengine` absent), `Allocating BlockCache size=` line, VM flags.
> 2. **Bands (replace the "≈" of B3f).** With N_total, U_i and D from the load listing, lo(K) = #{U_i + 33 > K} and hi(K) =
>    #{U_i + 33 + 2048 > K}; all Δ are against S0 of the same run. CLAIM bands: **R1** — ΔDataBlockCount(S1) ∈ [N_total −
>    hi, N_total − lo + 1] (the tail, + 1 for an `hbase:meta` data block); Δ`blockCacheSize`(S1, S2) ∈ [0, 4.2 MiB];
>    Δfailed(S1) ∈ [lo, hi + 2] and Δfailed(S2) ∈ [2·lo, 2·hi + 4] (+ 2 per scan: the pread-to-stream switch re-reads the
>    current block); WARN lines = ⌊F/50⌋ ≥ 1 for F = failed count at S2, each naming 4194304; Δ live `[B` (S1, S2) < 30 MiB.
>    **R2, R3** — ΔDataBlockCount(S1) ∈ [N_total, N_total + 1]; Δ`blockCacheSize`(S1, S2) ∈ [190, 205] MiB; Δfailed 0 at S1
>    and S2; Δ live `[B`(S2) ∈ [0.85 D, 1.15 D]. **R2 − R1** Δ live `[B`(S2) ≥ 150 MiB. **PC** — `blockCacheSize` at S1, S2 ≤
>    hard limit 1.2 × 0.99 × cap (cap = `blockCacheSize` + `blockCacheFreeSize` at S0); Δ`blockCacheSize`(S1, S2) ≥ 0.75 ×
>    cap; ΔDataBlockCount(S1) < N_total; evictions S0→S2 > 0; Δ live `[B`(S2) within Δ`blockCacheSize`(S2) ± 16 MiB. (B3f's
>    PC "≈ 100–120 MiB" of live heap is replaced: after an eviction the cache sits between 0.95 × cap minus one block and
>    0.99 × cap, ≈ 93–101 MiB, so 100–120 MiB was an arithmetic slip.) VALID bands: one HFile, N_total ∈ [47, 51], D ∈ [190,
>    205] MiB, hi(4,718,592) = 0; per run the policy check, cap = 0.4 (PC 0.1) × 1 GiB ± 2 %, both scans 2000 rows, failed
>    count 0 at S0, no evictions in R1–R3, histograms with `[B` and `Total`. Secondary (no band; they include `hbase:meta`
>    lookups and the re-read): hits and misses, jstat, histogram `Total`.
> 3. **B3g verdict words.** Row 1 with every CLAIM and VALID band → **Confirmed — caps**. Row 2 (R1 Δsize or Δ live `[B`
>    ≥ 150 MiB, or R1 caches ≥ N_total/2 blocks) → **Refuted — does not cap**. Row 3 (R2 like R1) → **Not confirmed**. Row 4
>    (R3 does not grow) and row 7 (BucketCache) and any VALID failure → **Invalid**. Row 5 (PC bands fail) → **Not
>    confirmed**. Row 6 (`blockCacheSize` flat in R1 but live `[B` grows ≈ D) is covered by row 2's heap test. New row 8:
>    the direction holds (R1 ≪ R2/R3 and failed ≈ N per scan) but another CLAIM band misses → **Partial** (does not settle).
"""
after("6. `cd $RUN/src && mvn -pl hbase-server clean` afterwards, or `rm -rf $RUN/src`, if disk is tight.", A1)
after("- Shows that K also bounds how far one insert can push `size` past the hard limit (8 × 0.99 × 1.2 ≈ 9.5 MiB).", A2)
after("| Part 2: 12 MiB block accepted under K = 4 MiB | Claim wrong |", A3)
after("- Data and logs total under 1 GiB.", A5)
after("   - Duration about 1 minute per run.", A6)
after("- The R1 vs R2 difference in Δ live `[B` should be ≥ 150 MiB.", A7)
open(p, 'w').write(s)
print('amended', p)
