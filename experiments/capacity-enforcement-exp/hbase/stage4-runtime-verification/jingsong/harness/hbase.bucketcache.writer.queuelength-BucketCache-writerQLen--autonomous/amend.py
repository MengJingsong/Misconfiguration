import sys
p = sys.argv[1]
s = open(p).read()
A = {}
A["**B2b. Knobs.**"] = """> **A1 (2026-12-08, stage 4 audit; replaces the build and run commands of B2a).** Node `pc99`, JDK 8 `1.8.0_514`,
> Maven 3.6.3 online. Per-case source copy `copy-source.sh pc99:$B/src` with
> `$B=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1` (not `rsync ~/hbase-2.6.7`).
> **No `mvn install`** (the 2.6.7 artifacts are already in the shared `~/.m2`; a case copy must not overwrite them). The class is
> copied to the path named above and run with
> `mvn -B -pl hbase-server test -Dtest=TestBucketWriterQueueLengthCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> by `harness/unit-run.sh run` (a `precheck` mode test-compiles only). JUnit 5 with `@TestMethodOrder` and plain loops over the
> values instead of `@ParameterizedTest`. The fork's JVM comes from `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag,
> so Parallel GC on JDK 8); the test logs `java.version`, max heap, collectors and arguments (`ENV` line). The test **records**
> every reading as an `O36|…` line (also written to `$O36_OUT`) and asserts only setup preconditions (cache enabled, writer
> reached the stall point); the frozen bands of A3 are evaluated by `harness/analyze.py`, which was checked on known-answer
> inputs before any reading (`run1/analyze-selftest.txt`). Surefire counts are read from the report, not Maven's exit code.

"""
A["**B2f. Predictions.**"] = """> **A2 (2026-12-08, stage 4 audit; procedure details of B2b-B2e, predictions unchanged except as A3 states).**
> - **U0 (the optional wiring check of B2b) is run:** `BlockCacheFactory.createBlockCache(conf)` with `hbase.bucketcache.ioengine=offheap`,
>   `hbase.bucketcache.size=64` and `hbase.bucketcache.writer.queuelength` = 16 / unset / 1024; record the number of writer queues
>   and each queue's `remainingCapacity()`.
> - **Part 1 control:** `T=1`, `N = 4·64+100 = 356` offers, `Q = N+1 = 357`. Part 1 arms offer the 8 generated blocks in rotation under
>   keys `"f"+i`. The per-queue split of the keys was computed from `BlockCacheKey.hashCode()` (`BlockCacheKey.java:125-127`) before the
>   run: every queue receives ≥ 4Q+33 offers for T=3 (e.g. 4,130/4,129/4,129 at Q=1024), so each queue can reach Q.
> - **Part 2:** a `prestart` record after the first Q offers (recorded only), then the records of B2e.
> - **Part 3:** `entered` has count T (3); writers start 100 ms after the 8 producers (keys `"p<id>_<n>"`); the sampler also records the
>   largest sum of queue sizes (recorded only).
> - **Part 4 instrument (replaces `getHeapMemoryUsage().getUsed()` after `System.gc()`×3):** that reading counts TLABs/eden the
>   reading thread holds (lessons of orders 16 and 26). Each reading is instead the live-object class histogram of the
>   `com.sun.management:type=DiagnosticCommand` MBean (`gcClassHistogram`, a full GC first), after `System.runFinalization()` +
>   `System.gc()` twice: its `Total` bytes and the instance counts of `BucketCache$RAMQueueEntry` and `HFileBlock`. Arms in order:
>   a **discarded warm-up arm** (Q=16), then Q=16, then Q=1024 (`T=3`, `N = 12Q+100`). Before each arm the test waits 2 s (the previous
>   cache's non-persistent `shutdown()` does not wait for its cleanup thread, `BucketCache.java:1846-1866, 1933-1944`); the baseline is
>   taken after construction and `waitForCacheInitialization`; the offers are made in a separate method that drops each fresh block.

"""
A["**B2g. Readings.**"] = """> **A3 (2026-12-08, stage 4 audit; corrects and freezes the B2f predictions).**
> - **H** is the `heapSize()` of the generated **8,192-byte** block, read once by the test (the `U1|H=` line). The "65,536 + per-block
>   overhead" above is a slip: B2c generates 8 KB blocks, and the Part 4 row already uses 8 KB.
> - **Retained copies counted from source (Part 4).** Per accepted offer: the `RAMQueueEntry` (`BucketCache.java:600`); the
>   `ramCache` map node (`:609`, `RAMCache.putIfAbsent` only calls `retain()`, `:2392-2400`, no copy of the data); the queue slot
>   (the queue's array is allocated at construction, before the baseline); the `BlockCacheKey` and its `"g<i>"` string; the
>   `HFileBlock` with its `SingleByteBuff`, `HeapByteBuffer`, `RefCnt` and `HFileContext`; and the 8,192-byte array (8,208 B with its
>   header). `writeToCache` is never reached (no writer). A rejected offer is removed again (`:625-628`) and is garbage. So each retained
>   entry is in **[8,208, 10,240] B**. Noise allowance **±2 MiB**: the histogram counts live objects exactly; the allowance covers
>   objects JUnit, surefire and logging create between the two histograms and the last fresh block an interpreter frame may keep.
> - **Bucket capacity for Part 2 (source):** 64 MiB / (4 × 525,312 B) = 31 buckets (`BucketAllocator.java:295-347`); an 8,205-B
>   serialized block takes a 9,216-B item, 228 per bucket, so 2Q = 2,048 items need 9 buckets, available from the 17 completely free
>   buckets of the largest size (`:208-240`, `:472-478`); 18.9 MB used < 0.95 × 64 MiB, so no `freeSpace`.
> - **Frozen bands** (integer counters exact; evaluated by `harness/analyze.py unit`):
>   - U0: 3 queues, each `remainingCapacity` = 16 / 64 (unset) / 1024.
>   - Part 1, every arm (T ∈ {1, 3}, Q ∈ {1, 16, 64, 1024}, N = 4TQ+100): each queue size = Q; ramCache = T·Q; failedInserts = N − T·Q;
>     heapSize = T·Q·H. Control (T=1, Q=357, N=356): queue 356, ramCache 356, failedInserts 0, heapSize 356·H.
>   - Part 2 (Q ∈ {16, 64, 1024}): `entered` fired; stalled (Σqueue, ramCache, failedInserts, heapSize) = (0, Q, 0, Q·H); after +3Q
>     = (Q, 2Q, 2Q, 2Q·H); after the gate opens ramCache 0, failedInserts 2Q, heapSize 0, backingMap 2Q.
>   - Part 3: 195 ≤ max sampled ramCache ≤ 395; failedInserts > 0.
>   - Part 4 (Q16, Q1024; warm-up arm discarded): live `RAMQueueEntry` = 3Q; ramCache = 3Q; failedInserts = N − 3Q;
>     ΔTotal ∈ [3Q·8,208 − 2 MiB, 3Q·10,240 + 2 MiB] = **[−1,703,168, 2,588,672] B** at Q=16 and **[23,117,824, 33,554,432] B** at Q=1024.
>   - Recorded only: `blockCount`, Part 2 `prestart`, Part 3 `maxQsum`/final state, Part 4 `HFileBlock` counts and baselines, the `ENV` line.

"""
A["**B2h. Controls.**"] = """> **A4 (2026-12-08, stage 4 audit; verdict words for B2g, rows unchanged).** **Confirmed — caps:** every A3 band met.
> **Refuted:** a ramCache above T·(2Q+1) (Part 3: above 395), a queue above Q, ramCache growing with offers while failedInserts
> stays 0 for Q < N, or ramCache equal at Q=16 and Q=1024 with failedInserts > 0. **Partial:** the direction holds (counts capped and
> following Q, failedInserts > 0) but an A3 band is missed (for example the Part 4 heap delta; B2g's "repeat with a heap histogram"
> is already the A2 instrument). **Not confirmed:** failedInserts 0 everywhere (limit never reached). **Invalid:** the cache is not
> enabled, `entered` never fires, or a part is missing (B2g's last row).

"""
A["**B3b. Knobs.**"] = """> **A5 (2026-12-08, stage 4 audit; replaces the build, the hbase-env.sh edits and `start-hbase.sh` of B3a).** No build: the
> node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (2026-12-07, `-Dhadoop.profile=3.0`) is copied to
> `$B/cluster/hbase` (environment.md §4). `harness/cluster-run.sh` writes `$B/cluster/conf/hbase-site.xml` with exactly the B3a
> properties (`hbase.rootdir=file://$B/cluster/data/hbase` etc.) and exports, instead of editing `hbase-env.sh`:
> `HBASE_CONF_DIR`, `HBASE_LOG_DIR=<run dir>/logs`, `HBASE_PID_DIR`, `HBASE_MANAGES_ZK=true`, `HBASE_HEAPSIZE=1G`,
> **`HBASE_OPTS=-Djava.net.preferIPv4Stack=true`** (non-empty, because `bin/hbase:158-170` adds `-XX:+UseConcMarkSweepGC` on JDK 8
> when `HBASE_OPTS` is empty, which conflicts with the RegionServer's `-XX:+UseG1GC`), and
> `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:MaxDirectMemorySize=3g -XX:+UseG1GC -Xloggc:<run dir>/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`
> plus, with the agent on, `-javaagent:$B/cluster/byteman/byteman.jar=script:$B/cluster/byteman/slow-writer.btm -Dorg.jboss.byteman.verbose=true`
> (the later `-Xmx4g` overrides `HBASE_HEAPSIZE`). Daemons are started with `hbase-daemon.sh start zookeeper|master|regionserver` and
> stopped with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost
> fails on these nodes, so `start-hbase.sh` cannot start a pseudo-distributed cluster). `jps` is replaced by the pid files and
> `ps`; `jcmd` is JDK 8's (`/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd`). Byteman 4.0.23 from Maven Central; the rule was parsed
> and type-checked against the distribution's jars (`org.jboss.byteman.check.TestScript`) and an instrument check (throw-away start,
> Q=8, agent on, no table) showed the `writerQLen=8` log line, Byteman's `inserting trigger into …ByteBufferIOEngine.write(…ByteBuff,long)`,
> `MaxHeapSize=4294967296`, `UseG1GC` and the `/conf` values, before the freeze (`run1/cluster/instcheck/`). Default ports
> 2181/16000/16010/16020/16030 were free.

"""
A["**B3f. Predictions.**"] = """> **A6 (2026-12-08, stage 4 audit; workload and procedure details of B3c-B3e, predictions unchanged).**
> - **Load:** the B3c command plus `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` (one region per
>   presplit range throughout); after `flush`, `major_compact 'TestTable'`, then wait until the RegionServer's
>   `compactionQueueLength` is 0 and exactly 10 HFiles are on disk, three readings 10 s apart, so every run reads the same file set.
> - **Restart per run:** a full restart (ZooKeeper, master, RegionServer) from the same data instead of `restart regionserver`;
>   ready when the master log shows `Master has completed initialization` and the RegionServer's `regionCount` is 12 (10 + `hbase:meta`
>   + `hbase:namespace`), then 30 s settle. The non-persistent bucket cache starts empty in every run.
> - **Runs, in this order:** A64, A16, A1024, A4096 (agent on, Q = 64, 16, 1024, 4096), then C1-16, C1-64, C1-1024, C1-4096 (agent off).
> - **Samples:** S0 before the scan loop; S1-S12 at 15 s marks from the loop start (a late sample keeps its own time); S13 after the
>   loop ends. Each sample: `jcmd <RS pid> GC.class_histogram` (full GC; rows `BucketCache$RAMQueueEntry`, `HFileBlock`, `[B`, `Total`;
>   full histogram kept gzipped) and the RegionServer `/jmx` `Server` bean (`blockCacheFailedInsertionCount`, `blockCacheCount`,
>   `l2CacheCount`, `l2CacheHitCount`, `l2CacheMissCount`, `blockCacheSize`). The scan loop runs under `setsid timeout 180`; a PE JVM
>   left after it is killed before S13.
> - **Checks per run:** the `Started bucket cache … writerThreadNum=3, writerQLen=<Q>` log line; Byteman lines in the RegionServer
>   `.out`; `VM.flags`; the effective `/conf` values.

"""
A["**B3g. Readings.**"] = """> **A7 (2026-12-08, stage 4 audit; corrects the transient term of the bound, counts retained copies).**
> - **Transient term.** `cacheBlock` runs in RegionServer RPC handler threads, not in the 10 client threads, and `hbase:meta`'s DATA
>   blocks also go to L2 (`CombinedBlockCache.java:71-79`). At most one transient `RAMQueueEntry` per handler (`BucketCache.java:609-627`),
>   so **P = 30 + 20 + 3 = 53** (`hbase.regionserver.handler.count`, metahandler and replication handler defaults,
>   `HConstants.java:1154-1172`). The bound column becomes **T·(2Q+1)+53 = 152 / 440 / 6,200 / 24,632** for Q = 16 / 64 / 1024 / 4096.
> - **Retained bytes per pinned entry (source).** With `hbase.server.allocator.pool.enabled=false` the allocator is the heap one, and a
>   data block is read into one array of `onDiskSizeWithHeader + hdrSize` (`HFileBlock.java:1699-1700, 1805`); `unpack` returns the same
>   block without compression; `getBlockForCaching` wraps the same `ByteBuff` (`BlockCacheUtil`, no copy) and `RAMCache.putIfAbsent`
>   only retains it. The writer's batch list and the queue hold the same `RAMQueueEntry` objects (`getRAMQueueEntries` clears the list
>   before the next `take()`, `:1565-1573`). PE rows are 26-byte keys with 1,000-byte values (≈ 1,052 B per cell), so a 64 KB block is
>   ≈ 63 cells, an array of ≈ 66.4 KB, plus ≈ 0.6 KB of objects: per entry **[64,000, 72,000] B**.

"""
A["**B3h. Controls.**"] = """> **A8 (2026-12-08, stage 4 audit; freezes the B3f predictions as bands and gives B3g verdict words).**
> Evaluated by `harness/analyze.py cluster`. For each agent-on run, Q ∈ {16, 64, 1024, 4096}, T = 3, P = 53:
> - **C-a:** every sample S0-S13: live `RAMQueueEntry` count ≤ T·(2Q+1)+P.
> - **C-b:** median count over S4-S12 (scheduled 60-180 s) ∈ [T·Q, T·(2Q+1)+P] = [48, 152], [192, 440], [3,072, 6,200], [12,288, 24,632].
> - **C-c:** `blockCacheFailedInsertionCount`(S12) − (S1) > 0; at Q=64 also (S2) − (S0) > 0 (B3e step 5).
> - **C-d:** extra live heap E = median `Total`(S4-S12, agent on) − median `Total`(S4-S12, C1 at the same Q) ∈
>   [N·64,000 − 48 MiB, N·72,000 + 48 MiB], N = the C-b median. Instrument: the histogram of live objects after a full GC (exact).
>   Allowance 48 MiB for differences between the arms that are not pinned blocks: in-flight scan state (≤ 10 handlers × one ≈ 66 KB
>   block and one ≈ 32 KB response), `backingMap`/`blocksByHFile` entries for blocks written to the engine (C1 up to ≈ 20,000 × ≈ 250 B,
>   agent on ≤ ≈ 11,000), the queues' arrays (3 × Q references).
> - **Validity** (all runs): the RegionServer log shows `ioengine=offheap`, `writerThreadNum=3, writerQLen=<Q>`; agent-on runs show
>   Byteman's `inserting trigger into org.apache.hadoop.hbase.io.hfile.bucket.ByteBufferIOEngine.write`, C1 runs none; `/conf` shows
>   `hbase.server.allocator.pool.enabled = false`.
> - **Recorded only, not banded:** the C1 counts and failed inserts (B3f expects ≪ T·Q for Q ≥ 64; C1 is the heap baseline of C-d and
>   the slow-writer control, not a part of the claim), the "expected steady" column, `HFileBlock` and `[B` rows, cache counts, Byteman
>   execution counts, PE iterations, the GC log.
> - **Verdict words.** **Confirmed — caps:** C-a to C-d met for every Q and validity met. **Refuted:** a C-a miss (blocks pinned
>   outside the bounded queues), or the agent-on medians flat across Q (median at Q=4096 ≤ 2 × median at Q=64) while failed inserts rise.
>   **Not confirmed:** failed inserts never rise and every median is below T·Q (writers not slowed or producers too slow), or a run
>   OOMs. **Partial:** the direction holds (C-a met, medians rise with Q, failed inserts rise) but a C-b, C-c or C-d band is missed
>   (B3g's "count follows Q but heap delta does not" is this row once the allocator check holds). **Invalid:** a validity check fails.

"""
for k, v in A.items():
    assert s.count(k) == 1, k
    s = s.replace(k, v + k)
open(p, "w").write(s)
