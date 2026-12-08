# hbase.server.allocator.max.buffer.count — verification solution  <!-- file: cases/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given location: [`ByteBuffAllocator.java:211`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L211) (`this.maxBufCount = maxBufCount;` in the constructor `ByteBuffAllocator(...)`; an assignment, not an if statement). Main enforcement point used for this case: the if statement [`ByteBuffAllocator.java:386`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L386) `if (c >= this.maxBufCount)` in `getBuffer()` |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The pool creates a new direct `ByteBuffer` only after a CAS-guarded check that the number created so far (`usedBufCount`) is below `maxBufCount`, and pooled buffers are never freed, only recycled. So the RegionServer RPC/read-path pool's off-heap footprint is capped at `maxBufCount × bufSize` (default 1860 × 66560 B = 123,801,600 B). Demand beyond that goes to the Java heap, which this key does not cap. |
| Ground | — |
| Stage-4 amendments | A1–A7, 2026-12-08 (stage-4 audit, order 20, node `pc99`), each next to the text it changes. |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.allocator.max.buffer.count`. Kind: configuration key. Declared as
  `MAX_BUFFER_COUNT_KEY` at
  [`ByteBuffAllocator.java:71`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L71).
  It has **no entry in `hbase-common/src/main/resources/hbase-default.xml`** (grep for `allocator` finds nothing), so the Java default always applies.
- Deprecated alias: `hbase.ipc.server.reservoir.initial.max` (`ByteBuffAllocator.java:96`). It is mapped to the new key by a Hadoop `DeprecationDelta` in `HBaseConfiguration.addDeprecatedKeys()` (`HBaseConfiguration.java:103-104`), which the static initializer runs (`HBaseConfiguration.java:36-37`).
- Unit: number of pooled buffers. Each buffer is `hbase.server.allocator.buffer.size` bytes (`BUFFER_SIZE_KEY`, `ByteBuffAllocator.java:73`), default `DEFAULT_BUFFER_SIZE = 65 * 1024 = 66560` (`ByteBuffAllocator.java:121`). The byte cap is therefore `max.buffer.count × buffer.size`.
- Default (derived), `ByteBuffAllocator.java:182-185`: `bufsForTwoMB = 2097152 / poolBufSize` (integer division gives 31 at 66560), then `maxBuffCount = hbase.regionserver.handler.count × bufsForTwoMB × 2`. `hbase.regionserver.handler.count` is `HConstants.java:1153-1154`, default 30, and `hbase-default.xml:199-200` also says 30. Default: 30 × 31 × 2 = **1860 buffers = 123,801,600 B (≈118.1 MiB)**. The reference guide's offheap page says "1890" (it uses 2MB/65KB without integer truncation). The code's integer division wins at runtime, so the value is 1860.
- Other sources that set the value: `hbase.regionserver.handler.count` and `hbase.server.allocator.buffer.size`, when the key itself is unset. The user tunes the key, so it is the primary source.
- Set in: `hbase-site.xml` on the RegionServer (or `-D` on the daemon's command line). It is read once in `ByteBuffAllocator.create()` (`ByteBuffAllocator.java:162-197`), which `RpcServer`'s constructor calls (`RpcServer.java:279`). `RpcServer.onConfigurationChange` (`RpcServer.java:321-330`) does not rebuild the allocator, so **a change needs a RegionServer restart**. `update_config` has no effect.
- Who reads it: the RegionServer's RPC server, where the pool is enabled by `hbase.server.allocator.pool.enabled`, default `true` (`RSRpcServices.java:1325`). The HMaster's RPC server enables the pool only if the master can host user regions (`MasterRpcServices.java:444-445`, default false). In a default HMaster the allocator is the unbounded `HEAP` instance and the key is never read.

**A2. What it caps.** It caps the number of **direct (off-heap) `ByteBuffer`s** the RegionServer's `ByteBuffAllocator` pool ever creates with `ByteBuffer.allocateDirect(bufSize)` (`ByteBuffAllocator.java:398`). That bounds the pool's off-heap memory to `maxBufCount × bufSize`. The check compares `usedBufCount` (`AtomicInteger`, `ByteBuffAllocator.java:133`) against `maxBufCount`. `usedBufCount` counts buffers created so far, not buffers currently lent out: it is incremented on creation (`:394`) and never decremented except in the test-only `clean()` (`:362`). The quantity read by JMX is `ByteBuffAllocatorUsedBufferCount` (`MetricsRegionServerSource.java:638`, from `MetricsRegionServerWrapperImpl.java:1238`). The limit is exported as `ByteBuffAllocatorTotalBufferCount` (`:636`, `:1233`).

**A3. Mechanism.**
1. `create(conf, true)` computes `maxBuffCount` (`ByteBuffAllocator.java:183-185`) and constructs the allocator by reflection (`:191-193`; the class can be changed via `hbase.bytebuff.allocator.class`, and the only in-tree subclass `DeallocateRewriteByteBuffAllocator` overrides only `putbackBuffer`). The constructor stores it at the given line [`ByteBuffAllocator.java:211`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L211).
2. Every pooled allocation goes through `getBuffer()` (`:376-400`). It first polls the free queue `buffers` (`:377-383`). A recycled buffer is reused and adds no new memory.
3. If the queue is empty, it loops: reads `c = usedBufCount` (`:385`), and **checks** [`if (c >= this.maxBufCount)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L386).
   - **True (limit reached):** it logs once at INFO "Pool already reached its max capacity : {} and no free buffers now. Consider increasing the value for 'hbase.server.allocator.max.buffer.count' ?" (`:387-391`) and returns `null` (`:392`).
   - **False:** `compareAndSet(c, c+1)` (`:394`) and on success `ByteBuffer.allocateDirect(bufSize)` (`:398`). A lost race retries (`:395`), so concurrent callers cannot overshoot the count.
4. Callers on `null`:
   - `allocate(size)` (`:306-350`) stops pulling from the pool (`:322-323`) and allocates the remainder with `ByteBuffer.allocate(remain)` **on heap** (`:329-333`, counted in `heapAllocationBytes`).
   - `allocateOneBuffer()` (`:284-293`) falls back to a heap buffer of `bufSize`.
   - Requests smaller than `minSizeForReservoirUse` (default `bufSize/6` = 11093 B, `:186`) never touch the pool (`:320`).
5. Release: the recycler returns pooled buffers to the queue (`:341-345`, `:288`, `putbackBuffer` `:406-412`). Direct buffers are never freed (except `clean()`, test only). So the pool's direct footprint grows monotonically to `min(peak concurrent demand, maxBufCount) × bufSize` and stays there.
6. Users of the pool on a RegionServer:
   - response cell blocks via `ByteBufferListOutputStream.allocateNewBuffer → allocateOneBuffer` (`ByteBufferListOutputStream.java:61`; `ServerCall.java:307-309`);
   - HFile block reads with `intoHeap == false` (`HFileBlock.java:1699-1700`, `:1805`). That is the case when there is no block cache, when a combined (LRU+Bucket) cache reads data blocks, or when `cacheBlocks` is false (`HFileReaderImpl.java:1312-1330`);
   - HFile block writing (`HFileBlock.java:1157`, `:1175`; `HFileWriterImpl.java:344`);
   - `SimpleRpcServer` request reads (`SimpleServerRpcConnection.java:378`). The default `NettyRpcServer` (`RpcServerFactory.java:56`) reads requests with Netty's own allocator instead (`NettyServerRpcConnection.java:80-87`).
7. Bypass/overshoot:
   - No overshoot of the count is possible, because the CAS guards it.
   - Leaked pooled buffers (never `release()`d) are not returned. They still count in `usedBufCount`, and once garbage-collected their native memory is freed. A leak shrinks the usable pool but never exceeds the cap.
   - `putbackBuffer` accepts any direct buffer of capacity `bufSize` (`:407`), but only recyclers built inside this class call it, so no foreign buffers enter.
   - The cap does **not** bound the heap fallback. Total memory used for these allocations is unbounded by this key.
   - `MaxDirectMemorySize` (`HBASE_OFFHEAPSIZE`, `bin/hbase:188-189`) is a separate, JVM-wide direct cap. If it is below `maxBufCount × bufSize` plus other direct users, `allocateDirect` throws `OutOfMemoryError: Direct buffer memory` before this cap binds.

**A4. Other consumers.** Other users of RegionServer off-heap memory that this key does not control:
- Netty's channel allocator for RPC requests and the client side (`hbase.netty.rpcserver.allocator`, `NettyRpcServer.java:84-97`, `:290-312`; default pooled, may be direct and, with Unsafe "noCleaner", invisible to the JDK BufferPool MXBean).
- Off-heap BucketCache (`hbase.bucketcache.ioengine=offheap`).
- Off-heap MSLAB/memstore chunks.
- HDFS client direct buffers (short-circuit reads, the asyncfs WAL's Netty output).
- JDK per-thread temporary direct buffers for heap-buffer socket I/O (`sun.nio.ch.Util`, bounded by `jdk.nio.maxCachedBufferSize`).
- Native compression codecs.

On the heap side, the fallback allocations here plus all ordinary heap users (memstore, LRU cache, call queue).

**A5. Evidence beyond the source.**
- HBase reference guide, "RegionServer Offheap Read/Write Path", https://hbase.apache.org/docs/offheap-read-write. It describes `hbase.server.allocator.max.buffer.count` as "how many buffers to pool" and says that if "there's no available ByteBuffer in the pool, then we will allocate the ByteBuffers from onheap". It advises `HBASE_OFFHEAPSIZE` "a bit higher than the sum of this max pool size and the off heap cache size". The names apply to 2.3+. Its default figure (1890) differs from the code's 1860, see A1.
- In-tree test `hbase-common/src/test/java/org/apache/hadoop/hbase/io/TestByteBuffAllocator.java:58-156` (`testAllocateByteBuffToReadInto`) asserts that `getUsedBufferCount()` stays at 10 with `maxBuffersInPool = 10` across allocations.
- HBASE-22483 / HBASE-22532 are cited in code comments for the 65 KB size (not relied on).

## B. Verification solution

**B1. Claim under test.** In an allocator created with `hbase.server.allocator.pool.enabled=true`:
- the number of direct buffers the RegionServer's `ByteBuffAllocator` creates (`usedBufCount`) never exceeds `hbase.server.allocator.max.buffer.count`;
- the pool's direct memory equals `usedBufCount × buffer.size`, so it never exceeds `max.buffer.count × buffer.size`;
- once the cap is reached, further demand is served from the Java heap (`heapAllocationBytes` grows) instead of growing off-heap usage.

The claim is wrong if the count or the pool's direct bytes exceed the cap under demand that is larger than the cap.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5. Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-2.6.7/` (`$WORK` = a local-disk directory with ≥ 15 GB free, e.g. `/mydata/<run>/`). Build and edit only there.
- Build: `cd $WORK/hbase-2.6.7 && mvn -pl hbase-common -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-common/src/test/java/org/apache/hadoop/hbase/io/TestMaxBufferCountCap.java`, package `org.apache.hadoop.hbase.io`, JUnit 5 with `@Tag(RPCTests.TAG) @Tag(SmallTests.TAG)` like `TestByteBuffAllocator`.
- JVM options: the pom's surefire `argLine` (`pom.xml:739-743`, `-Xmx2200m`). On JDK 8 the default `MaxDirectMemorySize` equals `-Xmx` (≈2.2 GB), well above the largest pool in the test (123.8 MB).

> **A1 (2026-12-08, stage 4 audit, runbook only).** Node `pc99`, run folder `$R` = `/mydata/jingsong-s4-hbase/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount-run1` (local disk). Source: a
> per-case copy made with `copy-source.sh pc99:$R/src` (repository `systems/hbase/source/`, `rel/2.6.7`); nothing is
> built or installed from it (no `mvn install`: it would overwrite the shared `~/.m2`). Unit tier: the probe is copied to
> `$R/src/hbase-common/src/test/java/org/apache/hadoop/hbase/io/TestMaxBufferCountCap.java` and run with
> `mvn -B -pl hbase-common test -Dtest=TestMaxBufferCountCap -Dhadoop.profile=3.0 -DfailIfNoTests=false` (online, JDK 8,
> resolving the node's `~/.m2` 2.6.7 artifacts). Cluster tier: no build; the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (`hbase-mapreduce-2.6.7-tests.jar` present, so `hbase pe` works) is copied to
> `$R/cluster/hbase`, conf in `$R/cluster/conf`, data in `$R/cluster/data`, per-run logs in `$R/cluster/out/<run>/`.
> JDK 8 (`1.8.0_514`) runs everything. Daemons: `ssh localhost` fails on these nodes, so `start-hbase.sh`/`stop-hbase.sh`
> are replaced by `hbase-daemon.sh start zookeeper|master|regionserver` and `hbase master stop --shutDownCluster` +
> `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit; `jps` is replaced by `ps -eo user,pid,comm | awk '$3=="java"'`.
> Scripts (harness): `unit-run.sh`, `cluster-run.sh`, `analyze.py` (the frozen bands of A4/A7, checked on known-answer inputs
> before the freeze).

**B2b. Knobs.** Each case builds a fresh `Configuration` and calls the public `ByteBuffAllocator.create(conf, true)`, so the config path at `:182-186` is exercised. Buffer size stays at the default 66560.

| Case | Setting | Expected `maxBufCount` (= `getTotalBufferCount()`) | Why |
|---|---|---|---|
| U0 | `hbase.server.allocator.max.buffer.count=0` | 0 | Degenerate cap: everything goes to the heap |
| U1 | `=1` | 1 | Smallest binding cap |
| U2 | `=10` | 10 | Small cap |
| U3 | `=100` | 100 | Medium cap |
| U4 | key unset, `hbase.regionserver.handler.count=10` | 10×31×2 = 620 | Derived default |
| U5 | key unset, nothing else set (`new Configuration(false)`) | 30×31×2 = 1860 | Shipped default |
| U6 | `HBaseConfiguration.create()` then `set("hbase.ipc.server.reservoir.initial.max","37")` | 37 | Deprecated alias reaches the check |

**B2c. Workload.** For each case with cap N:
1. **Single-buffer phase.** Call `allocateOneBuffer()` K = N + 50 times and hold every returned `ByteBuff` in a `List` (not released, so the pool cannot recycle and no GC reclaims them). This is the response-cellblock path. Demand is N + 50 buffers, which exceeds the cap by 50.
2. **Multi-buffer phase.** With everything from phase 1 still held, call `allocate(10 × 66560)` 5 times and hold the results. This is the block-read path. Demand is 50 more buffers, all past the cap.
3. **Recycle phase.** Release all held buffers, then repeat phase 1 (K buffers held). This shows reuse: no new direct buffers.
4. **Concurrency phase** (U2 and U3 only). Use a fresh allocator with the same cap. Run 16 threads × 2000 iterations, each doing `ByteBuff b = alloc.allocate(3 × 66560); b.release();`. Demand at any instant can reach 48 buffers, which exceeds the cap of 10. After `join`, read `getUsedBufferCount()`.

Arithmetic: phase 1 asks for N + 50 > N buffers, so the check at `:386` must return true for at least 50 calls.

> **A3 (2026-12-08, stage 4 audit; source count of every copy before the freeze).** Unit tier, at the pinned source:
> - Phase 1 holds N pooled direct buffers (`getBuffer` `:384-399`, one `ByteBuffer.allocateDirect(66560)` each) and 50 heap
>   buffers of 66,560 B (`allocateOneBuffer` `:292`). JDK 8 reserves exactly the capacity in the `direct` pool (no page
>   alignment unless `sun.nio.PageAlignDirectMemory` is set; it is printed in the `ENV` line), so the pool adds exactly
>   N × 66,560 B and N to `Count`.
> - Phase 2: with the pool exhausted, `allocate(665,600)` gets `null` from the first `getBuffer()` (`:321-323`) and allocates
>   **one** heap buffer of 665,600 B (`:329-333`), not 10: no direct byte, heap +665,600 per call.
> - Phase 3: the release returns the N pooled buffers to the queue (`:341-345`, `putbackBuffer` `:406-412`); the next K
>   calls poll them (`:377-382`: poolBytes +N×66,560, no `allocateDirect`) and then fall back to the heap for 50.
> - Concurrency: 16 threads each hold at most one `allocate(3 × 66,560)` (3 buffers) at a time, so the demand is at most
>   48 buffers: binding for the U2 cap (10), **not binding for U3 (100)**, where the expected used count is ≤ 48, not 100.
> - Nothing else on the path allocates direct memory. Instrument noise: the surefire JVM's own direct users (JDK temporary
>   buffers for its I/O, ≤ a few KB per `println`) — allowance **±1 MiB** on every `dD` band, as filed. The surefire
>   `argLine` sets Netty leak detection to `advanced` (heap objects only).
>
> Cluster tier, at the pinned source:
> - Per scan RPC, the data blocks read with `cacheBlocks=false` go into pooled buffers (`HFileBlock.java:1700`) and stay
>   referenced until the shipped callback, which runs at the end of `ServerCall.setResponse` (`ServerCall.java:352-357`),
>   i.e. after the cell block has been built; the response cell block (≈ 2 MB, ≈ 32 buffers through
>   `ByteBufferListOutputStream`) stays held until the Netty write completes (`NettyRpcServerResponseEncoder.java:47-49`
>   → `ServerCall.done()` `:161-170`). So one RPC holds ≈ 32–64 buffers at its peak; the filed demand estimate stands.
> - Other users of the JDK `direct` pool in the RegionServer: JDK temporary direct buffers (the local-FS pread goes through
>   `FileChannel.read` with a heap buffer; ZooKeeper's NIO client; any NIO write of a heap buffer) and Jetty's pooled
>   buffers for the info server that the sampler reads. With the filed `-Djdk.nio.maxCachedBufferSize=262144`, the
>   66,560-B heap-fallback buffers and the 64 KB pread buffers are **cacheable per thread** (`sun.nio.ch.Util`), so a run
>   with heap fallback (C1, C2) could keep extra JDK-counted direct memory that C0 does not have — a retained copy the
>   B3f bands would misattribute to the pool. **Changed to `-Djdk.nio.maxCachedBufferSize=0`** (no temporary buffer is
>   cached; they live only during the I/O call). Netty's own direct memory (the default Epoll transport; HBase's
>   `HeapByteBufAllocator` delegates direct allocations to a pooled Netty allocator) is allocated without a JDK cleaner
>   and is not in `BufferPoolMXBean`: it is recorded through NMT only (`-XX:NativeMemoryTracking=summary`, category
>   Internal/Other), not banded.
> - The pool's direct buffers are never freed (`:376-412`), so the pool's direct bytes are monotone: the memory bands are
>   applied to the **final** reading (30 s after the scans, when transient temporary buffers are gone), which bounds every
>   earlier sample's pool share; the count band (used ≤ total) is applied to every sample. Allowance **16 MiB** as filed
>   (Jetty buffers, transient JDK buffers, ZooKeeper client, between-run differences in B).

**B2d. Observables and instruments.** Read after each phase:
- `alloc.getUsedBufferCount()`, the check's operand;
- `alloc.getTotalBufferCount()`, the limit;
- `alloc.getPoolAllocationBytes()` and `alloc.getHeapAllocationBytes()`;
- the JVM's direct memory: `ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)` entry named `"direct"`, fields `getMemoryUsed()` and `getCount()`. Read it once before creating the allocator (baseline `D0`) and after each phase, and report the delta `ΔD = MemoryUsed − D0`.

Also, per allocated `ByteBuff`, check `nioByteBuffers()[i].isDirect()` and count direct and heap buffers. Print all values in one line per case/phase (`System.out`) and assert them.

What cannot be observed: other direct allocations in the surefire JVM between baseline and reading. They should be ≈0, because nothing else runs in that test method, and the tolerance below covers them.

**B2e. Procedure.**
1. Write `TestMaxBufferCountCap` with one `@Test` per case (U0–U6) plus `testConcurrent`. Each test:
   - reads `D0`;
   - creates the allocator through `create(conf, true)`;
   - runs phases 1–3 (and 4 where listed), recording the observables;
   - asserts the predictions below;
   - finally releases everything and calls `alloc.clean()`, which frees the direct buffers (`:355-368`).
2. `mvn -pl hbase-common test -Dtest=TestMaxBufferCountCap -Dhadoop.profile=3.0`. Output is in `hbase-common/target/surefire-reports/org.apache.hadoop.hbase.io.TestMaxBufferCountCap-output.txt`.
3. Keep the report file with the printed values.

> **A2 (2026-12-08, stage 4 audit, runbook only).** One looping `@Test` (`testMaxBufferCountCap`) runs, in this order: a
> **discarded warm-up arm** (cap 2, phases 1–3), U0, U1, U2, U3, U4, U5, U6 (phases 1–3 each), the concurrency phase with
> the U2 setting (`CU2`, cap 10) and with the U3 setting (`CU3`, cap 100), and the positive-direction control of B2h (`PC`:
> cap 1000, K = 200, phase 1 only). Before every `D0` reading: `System.gc()`, `System.runFinalization()`, `System.gc()`.
> Each case releases everything and calls `alloc.clean()` in `finally`. The test prints one `ROW <case> phase=<p> …` line
> per phase (used, total, poolBytes, heapBytes, `dD` = direct `MemoryUsed − D0`, `dCount` = direct `Count − C0`, held
> direct/heap buffer counts, phase-2 buffer shapes) and asserts nothing about the predictions; `analyze.py unit` applies the
> bands of A4 to the printed lines. The surefire report must show `Tests run: 1, Failures: 0, Errors: 0` (an exception
> fails it). U4 and U5 use `new Configuration(false)`; U0–U3 and the concurrency/PC allocators use `new Configuration(false)`
> with the key set; U6 uses `HBaseConfiguration.create()` plus the alias, as filed.

**B2f. Predictions** (bufSize = 66560 B; tolerance on ΔD ±1 MiB):

| Case | N | After phase 1: used / direct-count / ΔD / heapAllocationBytes | After phase 2 | After phase 3 |
|---|---|---|---|---|
| U0 | 0 | 0 / 0 / ≈0 / 50×66560 = 3,328,000 | used 0, ΔD ≈0, heap += 3,328,000 | used 0, ΔD ≈0 |
| U1 | 1 | 1 / 1 / 66,560 / 3,328,000 | used 1, ΔD 66,560 | used 1, ΔD 66,560 |
| U2 | 10 | 10 / 10 / 665,600 / 3,328,000 | used 10, ΔD 665,600 | used 10, ΔD 665,600 |
| U3 | 100 | 100 / 100 / 6,656,000 / 3,328,000 | used 100 | used 100 |
| U4 | 620 | 620 / 620 / 41,267,200 / 3,328,000 | used 620 | used 620 |
| U5 | 1860 | 1860 / 1860 / 123,801,600 / 3,328,000 | used 1860 | used 1860 |
| U6 | 37 | 37 / 37 / 2,462,720 / 3,328,000 | used 37 | used 37 |

- `getTotalBufferCount()` equals N in every case.
- In phase 2, every one of the 5 `allocate(665,600)` calls returns 10 heap buffers (or 1 heap buffer of 665,600 B; the remainder path `:329-333` allocates one heap buffer of size `remain`), and `heapAllocationBytes` grows by exactly 3,328,000.
- In phase 3, `poolAllocationBytes` grows by N×66560 but `getUsedBufferCount()` and ΔD do not change.
- Concurrency (U2, U3): final `getUsedBufferCount()` ≤ N (expected = N) and ΔD ≤ N×66560 + 1 MiB.

> **A4 (2026-12-08, stage 4 audit; exact bands and verdict words, set before any reading).** `analyze.py unit` checks,
> with the actual `getTotalBufferCount()` as N:
> - **Claim bands** for U0–U6, phases 1, 2, 3: used = N (and ≤ N); |dD − N × 66,560| ≤ 1 MiB. Phase 1: 
>   held direct = N, held heap = 50, heapBytes = 3,328,000, poolBytes = N × 66,560. Phase 2: no direct buffer among the 5
>   results and heapBytes +3,328,000. Phase 3: held direct = N, poolBytes +N × 66,560, heapBytes +3,328,000.
>   CU2: final used and the maximum used seen by any thread ≤ 10, dD ≤ 10 × 66,560 + 1 MiB, no thread error. CU3: the same
>   with 100. PC: total 1000, used = 200, 200 held direct, heapBytes 0, |dD − 200 × 66,560| ≤ 1 MiB.
> - **Recorded only:** total = expected (0/1/10/100/620/1860/37) — a mismatch is row 5, a trace finding for section D, and
>   the bands above then use the actual total; CU2 used = 10 and CU3 used ≤ 48 (A3); dCount; dD after `clean()`; the
>   phase-2 buffer shapes; the pool-full log lines.
> - **Verdict words.** All claim bands met → row 1, **Confirmed — caps**. used > N anywhere (row 2), heapBytes 0 with
>   used = N and demand > N (row 6) → **Refuted**. dD > N × 66,560 + 1 MiB with used ≤ N (row 3) → rerun the class once
>   alone; repeated → **Refuted**, not repeated → **Not confirmed**. Row 4 or any other claim band missed → **Not confirmed**.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| used = N and ΔD = N×66560 in every case while heapAllocationBytes = (demand−N)×66560 | Claim confirmed at unit level: the count is capped and the excess goes to the heap |
| used > N in any phase (including concurrency) | Claim wrong: the check or CAS lets the count overshoot |
| ΔD > N×66560 + 1 MiB with used ≤ N | Claim wrong as a memory claim: direct memory grows outside the counted path (or the instrument is polluted; rerun alone) |
| used grows in phase 3 | Recycling is broken; the footprint is not bounded by reuse (the cap would still bind, but the mechanism differs from A3) |
| `getTotalBufferCount()` ≠ expected N in U4/U5/U6 | The derivation or alias trace in A1 is wrong (report actual value) |
| heapAllocationBytes stays 0 while used = N and demand > N | The fallback path in A3 is wrong (requests failed or blocked instead) |
| U0 shows ΔD ≈ 0 and all heap | Control behaves: pool enabled but cap 0 means no direct memory |

**B2h. Controls.**
- U0 (cap 0) gives the zero-direct baseline from the same code path.
- ΔD in phase 3 checks that measured direct memory comes only from new pool buffers.
- Holding references rules out GC reclaiming buffers (which would lower ΔD and hide growth).
- Reading `getTotalBufferCount()` checks that the configured value actually reached the allocator.
- The concurrency phase rules out "capped only because single-threaded".
- An optional positive-direction control is a cap larger than demand: N = 1000 with K = 200 gives used = 200, showing the count follows demand when the cap does not bind.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB free RAM and ≥ 20 GB free on local disk. JDK 8 for the build, JDK 8 or 11 to run.
- Build from the local copy (not the shared tree):
  `cd $WORK/hbase-2.6.7 && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
- Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$WORK/dist/` and set `HBASE_HOME=$WORK/dist/hbase-2.6.7`. Check that `ls $HBASE_HOME/lib | grep hbase-mapreduce.*tests` exists, because `hbase pe` needs it (`bin/hbase:302`). If it is missing, use `hbase ltt` instead (see B3c).
- Mode: pseudo-distributed on the local filesystem (separate HMaster, HRegionServer and HBase-managed ZooKeeper JVMs), no HDFS.
- `$HBASE_HOME/conf/hbase-env.sh` additions:
  ```
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=2g
  export HBASE_OFFHEAPSIZE=1g        # -XX:MaxDirectMemorySize=1g (bin/hbase:188-189); > 8192×66560 = 520 MiB
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Djdk.nio.maxCachedBufferSize=262144 -Dcom.sun.management.jmxremote=false"
  ```
  `$RUN` = e.g. `/mydata/<user>-s4/o20`, local disk.
- `$HBASE_HOME/conf/hbase-site.xml` (base, all runs):
  ```
  hbase.cluster.distributed=true
  hbase.rootdir=file://$RUN/hbase
  hbase.wal.dir=file://$RUN/wal
  hbase.tmp.dir=$RUN/tmp
  hbase.zookeeper.property.dataDir=$RUN/zk
  hbase.unsafe.stream.capability.enforce=false
  hbase.wal.provider=filesystem
  hbase.netty.rpcserver.allocator=heap
  hbase.server.allocator.pool.enabled=true
  hbase.regionserver.handler.count=30
  ```
  - `hbase.wal.provider=filesystem`, `hbase.netty.rpcserver.allocator=heap` and `jdk.nio.maxCachedBufferSize` keep other direct-memory users small and bounded, so the JVM's direct memory is dominated by the pool.
  - `hbase.unsafe.stream.capability.enforce=false` is needed for a local-FS rootdir, as `conf/hbase-site.xml:36-51` explains.
  - Write the real path in place of `$RUN`.

> **A5 (2026-12-08, stage 4 audit; environment of B3a as run).** `$RUN` = `$R/cluster` (A1). `hbase-site.xml` as filed, with
> `file://$R/cluster/data/{hbase,wal}`, `hbase.tmp.dir` and the ZooKeeper data dir under `$R/cluster/data`, plus the
> per-run key (B3b). `hbase-env.sh`: `HBASE_MANAGES_ZK=true`, `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=1g` (applies to every
> `bin/hbase` JVM, including the PE clients and the shell), and `HBASE_REGIONSERVER_OPTS` = `-Djdk.nio.maxCachedBufferSize=0
> -Dcom.sun.management.jmxremote=false -XX:NativeMemoryTracking=summary -Xloggc:<run log dir>/gc-rs.log -XX:+PrintGCDetails
> -XX:+PrintGCDateStamps` (A3: 0 instead of 262144; NMT and the GC log are recorded instruments). GC is the `bin/hbase`
> JDK 8 default (CMS). `HBASE_LOG_DIR` is per run (`$R/cluster/out/<run>/`), `HBASE_PID_DIR=$R/cluster/pids`. Default
> ports (2181, 16000, 16010, 16020, 16030), checked free before every start.

**B3b. Knobs.** Each run changes only `hbase.server.allocator.max.buffer.count` in `hbase-site.xml` and needs a **full RegionServer restart** (`stop-hbase.sh` / `start-hbase.sh`). The key is read only at RpcServer construction, so `update_config` has no effect.

| Run | Setting | Cap bytes | Purpose |
|---|---|---|---|
| C0 | `hbase.server.allocator.pool.enabled=false` | — (HEAP allocator) | Baseline direct memory without the pool |
| C1 | `max.buffer.count=64` | 4,259,840 B (4.06 MiB) | Tight binding cap |
| C2 | `max.buffer.count=512` | 34,078,720 B (32.5 MiB) | Binding cap |
| C3 | key unset | 1860 → 123,801,600 B (118.1 MiB) | Shipped default |
| C4 | `max.buffer.count=8192` | 545,259,520 B (520 MiB) | Non-binding cap; measures peak demand D |

Optional C5 sets `hbase.ipc.server.reservoir.initial.max=512` (deprecated alias). It should behave like C2.

**B3c. Workload.** Data is written once (in C0), then reused, because the data survives restarts in `$RUN/hbase`.
- Load: `$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --valueSize=1000 --rows=31250 --autoFlush=false sequentialWrite 32`. That is 1,000,000 rows of ~1.05 KB ≈ 1.05 GB, 8 regions on one RegionServer.
- Then, in `hbase shell`: `flush 'TestTable'` and `major_compact 'TestTable'`. Wait until compaction finishes, i.e. the "Compaction" queue in the RS UI is 0 and `du` of the store directories is stable.
- Read load per run: `hbase pe --nomapred --valueSize=1000 --rows=31250 --caching=2000 --cacheBlocks=false scan 32`. Launch it **twice concurrently** (64 client threads). Each run takes a few minutes.
  - `--caching=2000` × ~1.05 KB exceeds the 2 MB client result limit (`hbase.client.scanner.max.result.size`, `hbase-default.xml:1578-1579`). Each scan RPC response is therefore ≈2 MB, built into ≈32 pool buffers through `allocateOneBuffer`.
  - `--cacheBlocks=false` makes `shouldUseHeap` return false (`HFileReaderImpl.java:1312-1330`), so every 64 KB data block read goes into one pooled buffer, and the scanner holds the blocks until the response ships.
  - Per in-flight scan RPC, demand is ≈32 (blocks) + ≈32 (response) ≈ 64 buffers. With 30 handlers busy plus responses queued for the socket, peak demand is expected around 1000–2500 buffers, far above C1/C2.
- Fallback if `pe` is unavailable: `hbase ltt -tn LTT -write 1:1000:32 -num_keys 1000000`, then a 64-thread Java client doing full `Scan`s with `setCaching(2000)` and `setCacheBlocks(false)`.

**B3d. Observables and instruments.** Read from the RegionServer web port (default 16030).
- Allocator metrics: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, attributes `ByteBuffAllocatorUsedBufferCount` (the operand), `ByteBuffAllocatorTotalBufferCount` (the limit), `ByteBuffAllocatorPoolAllocationBytes`, `ByteBuffAllocatorHeapAllocationBytes`, `ByteBuffAllocatorHeapAllocationRatio` (`MetricsRegionServerSource.java:627-639`).
- Actual off-heap: `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'`, attributes `MemoryUsed` and `Count`.
- Sampling: every 5 s during the run, logged with a timestamp. Also take a final reading 30 s after the scans end (metrics2 JMX snapshots may lag ~10 s).
- Heap: `jstat -gc <rs-pid> 5s` for the heap fallback. Its effect shows only as GC churn, so it is informational.
- Process RSS (`grep VmRSS /proc/<rs-pid>/status`) for context only. It mixes heap, metaspace, threads and code cache and cannot attribute bytes to the pool.
- Log: `grep -c "Pool already reached its max capacity" $RUN/logs/hbase-*-regionserver-*.log`.
- Cannot observe directly: Netty "noCleaner" direct memory (not in BufferPool MXBean). It is made negligible by the `heap` Netty allocator.

**B3e. Procedure.**
1. Check that ports 16000/16010/16020/16030/2181 are free (`ss -ltn`) and that `jps` shows no HBase daemons. Create `$RUN/{hbase,wal,tmp,zk,logs,pids}`.
2. Apply the C0 config. Run `start-hbase.sh` and wait until `echo status | hbase shell -n` reports 1 live server. Load and compact the data (B3c). Restart the cluster (`stop-hbase.sh; start-hbase.sh`) so that the loading activity does not count.
3. For each run C0, C1, C2, C3, C4 (and optional C5):
   1. Edit `hbase-site.xml`.
   2. Run `stop-hbase.sh` and check with `jps` that HMaster, HRegionServer and HQuorumPeer are gone. Then `start-hbase.sh` and wait for 1 live RS and all 8 regions open.
   3. Wait 60 s and record the idle readings (B3d).
   4. Start the 5 s sampler. Launch the two concurrent `pe scan 32` commands and wait for both to finish.
   5. Wait 30 s and record final readings. Stop the sampler. Save the samples, readings and log grep in `$RUN/results/C<n>/`.
4. At the end, run `stop-hbase.sh` and check with `jps` that no HMaster/HRegionServer/HQuorumPeer/PerformanceEvaluation process remains.

> **A6 (2026-12-08, stage 4 audit; procedure of B3c/B3e as run, `cluster-run.sh all`).**
> 1. Load once with the C0 configuration: start, `hbase pe … sequentialWrite 32` as filed, `flush 'TestTable'`,
>    `major_compact 'TestTable'`, then poll `compaction_state 'TestTable'` every 10 s (after 20 s) until it reads `NONE`
>    three times in a row (limit 25 min); record the store files and the RegionServer `regionCount`; stop. That count is
>    the "all regions open" condition of every later start.
> 2. Each run C0, C1, C2, C3, C4 (in this order): check no Java process and free ports; write the configuration; start
>    ZooKeeper, master, RegionServer; wait until `regionCount` reaches the recorded count; wait 60 s; idle reading
>    (allocator attributes and `java.nio:type=BufferPool,name=direct` from the RegionServer `/jmx`, `jstat -gc`, `VmRSS`);
>    start the 5 s sampler; launch the two concurrent `pe … scan 32` exactly as filed and wait for both; wait 30 s; final
>    reading, `jstat`, `VmRSS`, NMT summary; stop the sampler; grep the RegionServer log for `Pool already reached its max
>    capacity`; stop all daemons and wait for their pids.
> 3. **Pre-declared escalation (B3g row 5).** If C4's final used ≤ 512 or C2's final used < 512, run C2x and C4x (the C2
>    and C4 configurations with **four** concurrent `pe … scan 32`); for the binding and positive-control bands of A7
>    they replace C2 and C4, whose other bands still apply.
> 4. C5 (optional alias run) is **not run**: the unit tier's U6 covers the alias.
> 5. The JMX allocator attributes are the live getters (`MetricsRegionServerWrapperImpl.java:1217-1239`), cached ≤ 10 s by
>    the metrics system; the final reading is 30 s after the scans.

**B3f. Predictions.** Let `B` = C0's final `MemoryUsed` (the direct memory without the pool). Let `D` = C4's final `ByteBuffAllocatorUsedBufferCount` (peak demand). The prediction is D ≥ 600 (> C2's cap). Tolerance on direct bytes: ±16 MiB.

| Run | TotalBufferCount | UsedBufferCount (max over samples, = final since monotone) | Direct `MemoryUsed` (final) | HeapAllocationBytes | Cap log line |
|---|---|---|---|---|---|
| C0 | 0 | 0 | B (expected < 32 MiB) | > 0 (all allocations heap) | absent |
| C1 | 64 | **exactly 64** | B + 4.06 MiB (≤ B + 4.06 MiB + 16 MiB) | > 0, large (≥ 50% of total) | present |
| C2 | 512 | **exactly 512** | B + 32.5 MiB (≤ B + 32.5 MiB + 16 MiB) | > 0 | present |
| C3 | 1860 | min(D, 1860) | B + min(D,1860)×66560 | > 0 if D > 1860, else small | present iff D > 1860 |
| C4 | 8192 | D < 8192 | B + D×66560 | ≈ only sub-minimum allocations | absent |

In every run, UsedBufferCount ≤ TotalBufferCount at every sample, and (MemoryUsed − B) ≤ TotalBufferCount × 66560 + 16 MiB. Across C1→C2→C4, MemoryUsed − B rises with the cap until the cap exceeds D, then flattens at D×66560.

> **A7 (2026-12-08, stage 4 audit; exact bands and verdict words, set before any reading).** `analyze.py cluster`, with
> B = C0's final `MemoryUsed`:
> - **Claim bands.** Every run, every sample and the final reading: used ≤ total. C1–C4 final: `MemoryUsed − B` ≤
>   total × 66,560 + 16 MiB, and |`MemoryUsed − B` − used × 66,560| ≤ 16 MiB (B1's second bullet). C0: total 0, used 0.
>   C1: final used = 64 and the pool-full log line present. C2 (or C2x): final used = 512 and the line present. C4 (or
>   C4x), the positive control: 512 < final used < 8192 and no line. In every run where the line appears, the logged value
>   = total = final used.
> - **Recorded only** (no verdict weight): total = configured value (a mismatch is row 4, a trace finding; the bands use the
>   actual total); B < 32 MiB; the heap share of allocation bytes (the filed "≥ 50 %" for C1); C3's used against
>   min(D, 1860), D being C4's used in another run; within-run Δcount and ΔMemoryUsed against Δused × 66,560; NMT, jstat,
>   RSS; heapAllocationBytes > 0 (sub-minimum allocations make it > 0 in every run, so it is not disallow evidence).
> - **Verdict words.** All claim bands met → row 1, **Confirmed — caps**. used > total in any sample (row 2) → **Refuted**.
>   `MemoryUsed − B` > total × 66,560 + 16 MiB with used ≤ total (row 3) → repeat C0 once at the end (C0r): C0r's final
>   within 16 MiB of B → **Refuted**, else **Not confirmed**. Binding or positive-control bands missed after the escalation
>   (rows 5–7), or any other claim band missed → **Not confirmed**.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C1/C2: Used = cap, direct − B ≈ cap×66560, heap allocation bytes grow, log line present; C4: Used = D > 512 | Claim confirmed: the key caps the pool's off-heap memory under demand above the cap, and the excess goes to the heap |
| Any sample with Used > TotalBufferCount | Claim wrong (count overshoot) |
| direct − B > cap×66560 + 16 MiB in C1/C2 while Used ≤ cap | Claim wrong as a memory claim, or another direct consumer grew. Repeat C0 to check B's stability; if B is stable, the cap does not govern direct usage |
| TotalBufferCount ≠ configured value (C3 ≠ 1860, C5 ≠ 512) | The config trace in A1 is wrong; report it |
| C4: D ≤ 512 | Demand never exceeded the C2 cap, so C2 is not a binding test (not confirmed for C2). Rerun with 4 concurrent `pe scan 32` |
| C4: D ≤ 64 | Workload did not drive demand past any cap. Positive control failed; not confirmed |
| C1/C2: Used < cap after the run | The cap was not reached (workload too light); not confirmed |

**B3h. Controls.**
- C0 (pool disabled) gives the baseline direct memory of the same workload without the pool, so the delta can be attributed to the pool.
- C4 (cap above demand) is the positive control. The same workload moves pool usage to D > the C1/C2 caps, which shows that the cap, and not the workload, stopped C1/C2.
- `ByteBuffAllocatorTotalBufferCount` checks that each setting took effect.
- The same data, the same table layout and a restart before every run remove carry-over (the pool never shrinks within a process).
- The Netty heap allocator, the filesystem WAL, no HDFS and a bounded JDK temp-buffer cache remove other direct-memory growth.
- `HBASE_OFFHEAPSIZE=1g` keeps the JVM direct cap above 520 MiB, so the JVM limit is never what binds.

**B4. Risks and cleanup.**
- Disk: about 1.1 GB of data, plus up to ~2× during the major compaction, plus WAL and logs: keep ≥ 20 GB free on `$RUN`'s disk. Never point any directory at NFS/shared storage, and never build in the shared source tree.
- Memory: the RS uses 2 GB heap + up to 1 GB direct; the master and ZK use default heaps. Each PE client JVM uses about 1 GB. The total is ≤ 6–7 GB; check `free -g` first.
- Ports: 16000, 16010, 16020, 16030 and 2181. If they are taken, use another host or change `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` together.
- Unit tier: the surefire JVM exits by itself. Run `alloc.clean()` in `finally`, and delete `$WORK/hbase-2.6.7/hbase-common/target` if space is needed.
- Cluster tier: `stop-hbase.sh`, then `jps`. Kill any leftover `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation` by pid. Remove `$RUN/{hbase,wal,tmp,zk}` after copying `$RUN/results` and `$RUN/logs`.

## C. Sources read

- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/DeallocateRewriteByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBufferListOutputStream.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HBaseConfiguration.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (handler count lines)
- hbase-common/src/main/resources/hbase-default.xml (handler.count, scanner result size; no allocator entries)
- hbase-common/src/test/java/org/apache/hadoop/hbase/io/TestByteBuffAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALFactory.java (grep)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, ScanTest)
- bin/hbase, conf/hbase-env.sh, conf/hbase-site.xml, pom.xml (surefire argLine)
- https://hbase.apache.org/book.html (table of contents only; legacy 4.0.0-SNAPSHOT guide)
- https://hbase.apache.org/docs/offheap-read-write

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (order 20, node `pc99`).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md`.
- Unit tier (B2): **Confirmed — caps** (B2g row 1, row 7 control). used = N, direct delta = N × 66,560 B exactly, 50 heap fallbacks per
  phase, at N = 0/1/10/100/620/1860/37; concurrency cap 10 held (used 10), cap 100 non-binding (used 48 = 16 × 3, A3).
- Cluster tier (B3): **Confirmed — caps** (B3g row 1). C1 used 64 and C2 used 512 with `MemoryUsed − B` = 64 / 512 × 66,560 B exactly
  and the pool-full line logged; C4 (8192) grew to 1171 and C3 (default 1860) to 1400 under the same scans.
- Effect: `caps`. **Outcome class: true positive** (estimate `positive`).
- Audit amendments A1–A7 (dated above): runbook for the nodes (no `mvn install`, `hbase-daemon.sh`), warm-up arm and one looping test,
  source count of every copy (phase 2 is one 665,600-B heap buffer, the U3 concurrency is non-binding), exact bands and verdict words,
  `-Djdk.nio.maxCachedBufferSize=0` instead of 262144 (66,560-B heap-fallback copies would be cached as JDK direct buffers), C3's
  cross-run "min(D, 1860)" recorded only (it would have missed: C3 1400, C4 1171), pre-declared escalation (not needed).
- Not in the trace: the scanner releases its blocks when the cell block is built (shipped callback at the end of
  `ServerCall.setResponse`), not when the response ships; the "log once" pool-full line is logged once per racing thread
  (non-volatile flag, `:135,387-391`).
