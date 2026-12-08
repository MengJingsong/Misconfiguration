import sys
p = sys.argv[1]
t = open(p).read()


def ins_after(anchor, text):
    global t
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, anchor + text)


A1u = """

> **A1 (stage 4, 2026-12-08) — unit environment and build (replaces the three build bullets above and B2e step 2).**
> Node `pc99`, JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online. The source copy is made with
> `copy-source.sh pc99:$R/src` (`$R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1`), not
> `rsync ~/hbase-2.6.7`; there is **no** `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts; the node's
> `~/.m2` already holds the build). The test runs from the copy as
> `mvn -B -pl hbase-server test -Dtest=TestAdaptiveLruAcceptableCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g -DfailIfNoTests=false`
> (`unit-run.sh run`). Surefire's JVM options come from `hbase-surefire.argLine` (`pom.xml:739-743`): `-Xmx1g -Xms1000m`, no GC flag,
> so Parallel GC on JDK 8; the test prints the heap max and the GC names (`ENV` line). Pass/fail is read from the surefire
> counts, not Maven's exit code."""
ins_after("- JVM: the surefire fork with `-Dsurefire.Xmx=1g` (`pom.xml:725-743`). The test prints `heapMax` as the JVM reports it.", A1u)

A2 = """

> **A2 (stage 4, 2026-12-08) — harness (B2e step 1).** The class above is run with the same knobs, arms, workload and
> observables, but as **one ordered `@Test`** (JUnit 5 does not run methods in declaration order): ENV line, a **discarded
> warm-up arm W** (mode R at f = 0.10; heap baselines are taken only after it, lessons of orders 2/7), then S 0.05/0.10/0.20,
> S acc 0.80/min 0.70, A 0.05/0.10/0.20, R 0.10/0.20, ctrl. Changes that do not move any prediction: `usedAfterGc()` also runs
> `System.runFinalization()` (order 3); `LruAdaptiveBlockCache.shutdown()` throws `NullPointerException` for a cache built
> without an eviction thread (`:1343`, every mode-S cache and ctrl; the filed class would error in those five tests), so it
> is caught and printed (`SHUTDOWN_NPE`); each READING line also prints `O`, `min` (via reflection on `minSize()`), `s` (the
> accounted step of the first insert), `afterLoop`, `evictedBlocks`, `pct` (= `getCacheDataBlockPercent()`), `used0/used1`;
> mode S prints a `SYNC` line counting, per insert, the crossings of `currentAcceptableSize` (`before + s > acc`), the
> returns where the size fell (the inline eviction), the post-eviction sizes and any return above acc; mode R prints a
> `RELEASE` line (heap freed when the cache is dropped, recorded only). The class is `TestAdaptiveLruAcceptableCap.java` in the
> stage-4 harness folder; `analyze.py` applies the bands of A3/A4 and was checked on known-answer inputs before any reading."""
ins_after("""   (or the console if output is not redirected).""", A2)

A3u = """

> **A3 (stage 4, 2026-12-08) — exact unit bands, retained copies and allowances (amends B2f/B2g; derived from source before
> any reading).**
> - *Arithmetic as the code does it:* `m = (long)(heapMax x f)` in float (`MemorySizeUtil.java:327`); `acc` and `min` =
>   `(long)Math.floor(m x factor)` with a float product (`:1301-1307`); `hard = (long)(1.2f x acc)` in float (`:523`). The
>   bands use the printed `m`, `acc`, `min`, `hard`, `s`, `O` and check them against this arithmetic (validity).
> - *Mode S:* `evict()` frees whole blocks until `freed >= size - min` (`:756`, `BlockBucket.free` `:904-921`; with only
>   single-priority blocks the single bucket frees all of it), so every inline eviction leaves the size in **(min - s, min]**,
>   and **end ∈ (min - s, acc]** (the filed `[min, acc]` misses the low side by up to one block). maxSeen ≤ acc and ≥ min (as
>   filed). Every crossing of `currentAcceptableSize` runs exactly one `evict()` and nothing else does: crossings = evictions =
>   size drops (direct disallow evidence). The eviction count is the exact step simulation of these rules from the printed
>   `O, s, acc, min, n` (±1), in [45, 55] for 0.99/0.95 and [19, 25] for 0.80/0.70 (the filed "48–50" used 3.0 x m inserted;
>   `n x s` is ≈ 3.008 x m, giving ≈ 49–50); failedInserts = 0; `m` ratio 1 : 2 : 4 (±0.1 %); end and maxSeen 1 : 2 : 4 (±5 %;
>   the filed row had no tolerance).
> - *Mode A (and R):* one inserter reads `size` before adding (`:521`, `:540`) and only the eviction thread lowers it, so
>   **maxSeen ≤ hard − 1 + s**; end ≤ acc after the wait; evictions ≥ 1; failedInserts > 0 only if maxSeen ≥ hard (exact for
>   one inserter). The filed lower bound "maxSeen ≥ acc" is **not banded** (the eviction thread may run before the after-return
>   sample; it is not needed by the claim) and is recorded only.
> - *Mode R retained copies:* `realBlock()` is a base-class `HFileBlock`, whose `isSharedMem()` is `true` (`HFileBlock.java:733`),
>   so `asReferencedHeapBlock` deep-clones it (`:470-472`, `HFileBlock.deepCloneOnHeap` `:2214-2218`, copying `limit` = 65,536 B):
>   **one retained 65,536-B array per cached block** plus the clone's `HFileBlock`, `ByteBuff`, `ByteBuffer` and ref-count objects,
>   the per-block `HFileContext` (shared by original and clone), the key, the `LruCachedBlock` and the map node. The original
>   65,569-B array is garbage once `cacheBlock` returns; evicted clones are released (HEAP allocator) and garbage. `HFileBlock.heapSize()`
>   (`:719-727`) counts the fixed overhead, the context and the aligned buffer, so real ≈ accounted per block within ≈ 1 %; the
>   cache's own non-block heap (map table, `CacheStats`, thread objects) is < 0.2 MB. **Noise allowance:** heap = post-GC used
>   after `runFinalization` + 3 x GC, baselines only after warm-up W; the filed ±15 % (≥ 13 MB at f = 0.10) covers the fresh-JVM
>   baseline drift seen before (8–18 MB, orders 2/7) and GC noise. Bands: |heapDelta − end| ≤ 0.15 x end (heapDelta > 1.15 x end is
>   the filed refute row); heapDelta(0.20)/heapDelta(0.10) ∈ [1.7, 2.3] (the filed "≈ 2", ±15 %).
> - *ctrl:* size = O + n x s exactly (the filed "≈ 0.5 m + overhead"), evictions 0, blocks = n, size < acc."""
ins_after("| ctrl | — | ≈ 0.5 m + overhead | 0 | blocks = n: below acceptable nothing is evicted |", A3u)

A4u = """

> **A4 (stage 4, 2026-12-08) — verdict words, unit tier.** Every band of A3 met → **Confirmed — caps**. A refute row of the table
> above → **Refuted**: S maxSeen > acc or a return above acc; S or A end > acc after 15 s; A maxSeen > hard + 3 x s; R heapDelta
> above 1.15 x end; no scaling with f (end or maxSeen ratio 0.20/0.05 < 2). The ctrl row → **Not confirmed** (the harness is
> uninterpretable). Any other band missed (eviction count, the (min − s) low edge, heapDelta < 0.85 x end, the ratio tolerances) →
> **Not confirmed**. A failed validity check (surefire not 1/0/0, missing lines, `m`/`acc`/`min`/`hard` not the code arithmetic,
> `pct` ≠ 100) → **Invalid**. `analyze.py unit` applies exactly this."""
ins_after("| ctrl: evictions > 0 or size ≪ 0.5 m | the harness itself evicts or loses blocks; the other readings cannot be interpreted |", A4u)

A1c = """

> **A1/A5 (stage 4, 2026-12-08) — cluster environment, build and pins (replaces B3a's build and start/stop commands).**
> No build: the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied to `$R/cluster/hbase` (`hbase version`
> 2.6.7, 272 `lib/` entries incl. `hbase-mapreduce-2.6.7-tests.jar`, so `bin/hbase pe` works). Conf in `$R/cluster/conf`
> (`HBASE_CONF_DIR`), data in `$R/cluster/data/{root,wal,tmp,zk}`, logs per arm in `$R/cluster/out/<arm>/`. Daemons are started
> with `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails, so `start-hbase.sh` does not work in
> pseudo-distributed mode) and stopped with `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for
> each JVM pid; `ps` replaces `jps`. `hbase-env.sh` as filed plus `HBASE_OPTS="-XX:+UseG1GC"` (without it `bin/hbase:158-170`
> adds `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the RegionServer's `-XX:+UseG1GC`) and a GC log for the
> RegionServer; the RegionServer still gets `-Xms2g -Xmx2g` (the later `-Xmx` wins). `hbase-site.xml` as filed (keys
> `hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper dir, `AdaptiveLRU`, `hfile.block.cache.size=<knob>`, memstore 0.4,
> no `hbase.bucketcache.ioengine`) plus **pins that keep the HFiles identical between arms (A5):** `hbase.wal.provider=filesystem`,
> `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` with the table created by `pe --presplit=4` (4 regions; a
> single 2.1 GB region would split under the default SteppingSplitPolicy), compactions enabled for the load and the filed major
> compaction, `hbase.regionserver.compaction.enabled=false` in the read arms; the store-file count and bytes are recorded before
> and after every arm. A log4j2 logger at TRACE for `org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache` records every
> `evict()` run ("eviction started; Attempting to free X of total=Y", `:758-760`): the direct evidence that `:550` started an
> eviction above acc."""
ins_after("  cache-on-write at their false defaults.", A1c)

A3d = """

> **A3 (stage 4, 2026-12-08) — instruments (amends B3d).** JMX is read by `jmxread.py` (python, same bean and attributes as the
> curl above) every 1 s into `samples.txt`, and once per reading. JMX values are cached up to 10 s, so the rest readings B1/B2 are
> taken **25 s** after each scan (the filed 15 s is shorter than the 10-s cache plus the 10-s eviction wake). **Retained heap H**
> is the `Total` bytes of `jcmd <pid> GC.class_histogram` (JDK 8 `jcmd`), taken after two `jcmd GC.run`: the histogram forces a
> full GC and counts live objects only, so it is read at the GC itself with the workload quiesced (lesson of order 14); the filed
> `jstat -gc` S0U+S1U+EU+OU is recorded next to it but not banded (Eden refills during the 2-s sleep). H0/B0 are read after
> the regions are online and before the first scan; H1/H2 after B1/B2. The peak between samples is bounded with the TRACE totals:
> every eviction run logs the size it started from."""
ins_after("Bound it with the hard-limit math and\n  `blockCacheFailedInsertionCount`.", A3d)

A5e = """

> **A5 (stage 4, 2026-12-08) — procedure as run (amends B3e; `cluster-run.sh all`).** Load: start at f = 0.40,
> `pe --nomapred --rows=2000000 --valueSize=1000 --presplit=4 sequentialWrite 1`, `flush`, `major_compact`, poll
> `compaction_state` every 10 s until `NONE` **and** one HFile per region, record the store files and `du -sb`, stop. Then in
> this fixed order, each a full restart of all three daemons: F010 (0.10), F020 (0.20), F040 (0.40), C1 (0.40, `--cacheBlocks=false`),
> C2 (0.40, `--rows=300000`). Each arm: start; wait for 4 regions online + 10 s; JMX B0 (M = size + free); heap H0; sampler on;
> scan pass 1 (`pe --nomapred --rows=<rows> --cacheBlocks=<b> scan 1`); idle 25 s; JMX B1; RS-log extract of pass 1; heap H1;
> scan pass 2; idle 25 s; JMX B2; extract; heap H2; sampler off; stop; check no java process and no listener on
> 2181/16000/16010/16020/16030. C1 and C2 run two passes like step 3. No `jps`; the scans use PE's default caching (30)."""
ins_after("6. Tear down: `stop-hbase.sh`; `jps` must show none of HMaster, HRegionServer or HQuorumPeer, and no PE process.", A5e)

A3c = """

> **A3 (stage 4, 2026-12-08) — exact cluster bands, retained copies and allowances (amends B3f; derived from source before any
> reading).** `M` = `blockCacheSize + blockCacheFreeSize` at B0 must equal `(long)(heapMax x f)` in float with heapMax =
> 2,147,483,648; `acc`, `min`, `hard` by the code arithmetic of the unit A3. *Copies per cached block:* one heap copy of the
> block (a deep clone of a pooled/shared buffer, `:470-472`, or the retained exclusive heap block, `:476`) plus its `HFileBlock`,
> `ByteBuff`, key, `LruCachedBlock` and map-node objects; leaf/intermediate index blocks are cached too (always, `HFileBlockIndex.java:309`)
> and counted in `size`; the accounting charges `HFileBlock.FIXED_OVERHEAD` + `fileContext.heapSize()` per block although a reader's
> `HFileContext` is shared (over-count ≈ 0.3 %); blocks evicted while an RPC holds them are freed when the RPC ends (scans are finished
> and the PE client has exited before every heap reading). **BC** = 70,000 B, the largest accounted size of one cached data block
> (64 KiB + one ≈ 1.06 KB cell + header/checksum + ≈ 400 B of objects). Bands:
> - **cap:** max(1-s samples, TRACE "eviction started … total=" values, B1, B2) ≤ **hard + 2·BC** (one scanner inserts
>   sequentially: one block past the read of `size`, plus one block for the 0.01-MB rounding of the TRACE value);
> - **at rest:** B1, B2 ∈ **[min − BC, acc]** — the 10-s self-wake `evict()` takes any size above min down to ≤ min, by whole
>   blocks (the filed [0.95 M, 0.99 M] corrected on the low edge by one block);
> - **disallow evidence:** evicted blocks grow B0 < B1 < B2, and in each pass ≥ 1 eviction run started from a total above acc;
> - **heap:** |(H1 − H0) − (B1 − B0)| ≤ 0.15 x (B1 − B0), and the same for pass 2 (B3g's "growing pass over pass"). The ±15 % is the
>   filed tolerance; it holds the fresh-JVM baseline drift seen before (≤ 18 MB, orders 2/7: ≤ 9 % of the smallest B1 − B0 ≈ 195 MiB),
>   RegionServer idle churn and the 0.3 % over-count;
> - **scaling:** B(0.20)/B(0.10) ∈ [1.9, 2.1], B(0.40)/B(0.10) ∈ [3.8, 4.2] for B1 and B2 (the filed ±5 %);
> - **C1:** B − B0 ≤ **8 MiB** (index blocks are still cached with `cacheBlocks=false`: ≈ 33k leaf entries ≈ 2–3 MB), |H − H0| ≤ 50 MiB
>   (filed), 0 evicted blocks;
> - **C2:** B1 − B0 ∈ [0.85, 1.15] x 0.15 x S_disk, with S_disk the store-file bytes after the major compaction (300,000 of the
>   2,000,000 equal-sized rows); B2 < acc; 0 evicted blocks. The filed "≈ 330–360 MiB" is replaced: it was not derived, and
>   ≈ 1,055 B per cell x 300,000 rows gives ≈ 305 MiB.
> - Failed insertions are recorded (with the TRACE reject lines), not banded: a refusal happens only at `size ≥ hard` by
>   construction of `:524`."""
ins_after("""- C2: blockCacheSize rises to about the scanned data volume (≈ 330–360 MiB including overhead), below 0.99 M, with
  evictions = 0.""", A3c)

A4c = """

> **A4 (stage 4, 2026-12-08) — verdict words, cluster tier.** Every A3 band met, C1 and C2 met → **Confirmed — caps**. A refute
> row → **Refuted**: the cap band exceeded; B1/B2 above acc; H − H0 > 1.15 x (B − B0); no scaling (ratio 0.20/0.10 < 1.5 or
> 0.40/0.10 < 3.0). C1 or C2 missed → **Not confirmed** (control). Any other band missed (low edge, heap < 0.85 x, ratio tolerance,
> disallow evidence) → **Not confirmed**. A failed validity check (heap max ≠ 2 GiB, M ≠ the code arithmetic, the cache not
> `LruAdaptiveBlockCache`, a pass not 2,000,000 / 300,000 rows, regions ≠ 4, store files changed, one HFile per region not reached
> after the load) → **Invalid**. `analyze.py cluster` applies exactly this."""
ins_after("| C1 grows like the main runs | the growth is not the block cache; another consumer explains the heap |", A4c)

A1r = """

> **A1 (stage 4, 2026-12-08).** Run data of this case: `$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1`
> on `pc99` (source copy, distribution copy, data, logs); `rm -rf $R` is replaced by trimming it to logs, conf, harness and readings
> after the run. One case per node under `/mydata/s4/NODE-LOCK` (held by the coordinator)."""
ins_after("- The unit tier allocates at most about 250 MiB of live blocks in a 1 GiB fork.", A1r)
open(p, 'w').write(t)
print('ok')
