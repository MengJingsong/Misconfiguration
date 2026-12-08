# Writes amendments A1-A6 (order 38, 2026-12-08, before any reading) into a copy of the case file: amend.py <case-amended.md>
import sys
p = sys.argv[1]
s = open(p).read()
def ins_before(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
def ins_after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)
RUN = '/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2-run1'

ins_after("| Ground | — |\n", "| Stage-4 amendments | A1–A6, 2026-12-08 (stage-4 audit of order 38, before any reading), next to the text they change |\n")

ins_before("**B2b. Knobs.**", """> **A1 (2026-12-08, stage-4 audit; amends B2a and B2e).** Run on node `pc75` in the per-case folder
> `""" + RUN + """` (`$RUN`). The source copy is made with
> `copy-source.sh pc75:$RUN/src` (the pinned `rel/2.6.7` tree with a git baseline), not `rsync ~/hbase-2.6.7 /mydata/wq-unit`.
> **No `mvn … install`**: it would overwrite the shared `org.apache.hbase:*:2.6.7` artifacts in `~/.m2`, which already hold the
> node's full build (environment.md §3). The test runs online from the copy:
> `mvn -B -pl hbase-server test -Dtest=TestWriterQueueCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`,
> then the same for upstream `TestBucketWriterThread` (regression check, recorded only). The JVM is the module default as filed
> (`hbase-surefire.argLine`: `-enableassertions -Xmx2200m -Xms1000m`, no GC flag → Parallel GC on JDK 8; `pom.xml:728-743`).
> Outcome is read from the surefire counts and the `O38-` lines, not from Maven's exit code. Script: `harness/unit-run.sh`
> (`precheck`: copy the class, test-compile; `run`).
>
> **A2 (2026-12-08; amends the B2a class, B2c and B2d).** The class as run is `harness/TestWriterQueueCap.java`. It keeps the
> filed `NoWriterBucketCache` (same constructor and arguments, `startWriterThreads()` overridden), the filed `fill()` (fresh
> 64 KiB blocks offered with `cacheBlock(key, block)`, i.e. `wait = false` → the offer at `:623`, until every queue is full, then
> `EXTRA = 1000` more), the filed arms and U2 steps. Changes:
> (a) **one ordered `@Test`** (JUnit 5 does not order the filed six methods) that runs a **discarded warm-up arm** (T = 3, Q = 64)
> first, then U1 at (T, Q) = (3, 1), (3, 16), (3, 64), (3, 256), (1, 64), then U2: a fresh JVM's first heap baseline carries
> first-use state (lessons of HBase orders 2/7);
> (b) **no assertions**: each arm prints one `O38-U1` / `O38-U2` line and `harness/analyze.py` applies the bands of A3 (a failed
> assertion would skip the later arms);
> (c) **retained heap is read TLAB-free**: the JVM's own `jcmd <pid> GC.class_histogram` (live objects, forced full GC) after
> `runFinalization` + `System.gc()` twice: `Total` bytes, `[B` bytes and the live `BucketCache$RAMQueueEntry` count. The filed
> `MemoryMXBean…getUsed()` after `System.gc()` counts TLAB/eden handed to the reading thread (orders 16/26 missed bands on it);
> (d) the admitted set is **predicted per key before the offer** with the source's own queue rule
> (`(key.hashCode() & 0x7FFFFFFF) % T`, `BucketCache.java:612`): each fill starts with empty queues and nothing drains, so queue
> i admits exactly the first Q of its offers; staged count, per-queue sizes and `heapSize()` are predicted exactly;
> (e) **U2 holds no block at the after-drain reading**: the filed test keeps the drained `batch` list alive (it prints
> `batch.size()` after the drain), which would keep the 64 drained blocks in the "after drain" heap reading; the amended test
> records the size, then clears the list before reading;
> (f) a fill that ends on the loop limit before every queue is full is flagged in its line (validity).
> Instrument checks before the freeze: test-compile BUILD SUCCESS (`run1/unit/unit-run-precheck.log`); `analyze.py` on
> synthetic known-answer inputs (`run1/known-answer-results.txt`).

""")

ins_before("**B2h. Controls.**", """> **A3 (2026-12-08; amends B2f and B2g: frozen unit bands and rows).** Per arm (T, Q), S = T·Q:
> - **U-V (validity):** surefire `Tests run: 1, Failures: 0, Errors: 0`; `O38-ENV` and `O38-END` printed; every arm `init=true`,
>   `allFull=true`, every queue offered more than Q times (limit reached and passed); U2 fills not flagged.
> - **U1a:** per-queue sizes = [Q]·T = predicted; `queued` = `staged` (`ramCache` size) = `blockCount` = S, exactly.
> - **U1b:** `failedInserts` = attempts − S, exactly (every further offer took the `!successfulAddition` branch, `:625-628`).
> - **U1c:** `heapSize()` = Σ `heapSize()` of the predicted admitted blocks, exactly (`:630-631`).
> - **U1d:** live `RAMQueueEntry` in the histogram, H1 − H0 = S, exactly.
> - **U1e (retained heap):** histogram `Total` H1 − H0 ∈ [S × 65,552 − 1 MiB, S × 67,000 + 2 MiB]. Every retained copy counted
>   from source: a staged block is the offered `HFileBlock` itself (`RAMQueueEntry` holds the reference; `RAMCache.putIfAbsent`
>   only retains, `:2390-2398`), i.e. one `byte[65536]` (65,552 B with array header) plus ≈ 0.4–0.8 KB of objects (`BlockCacheKey`
>   and its random-long `String` name, `HFileBlock`, `SingleByteBuff` + `HeapByteBuffer`, `HFileContext`, `RAMQueueEntry`,
>   `ConcurrentHashMap` node). The writer queues' arrays are allocated in the constructor, before H0. A rejected block is
>   released by `ramCache.remove` (`:627`) and the test keeps no reference, so it is garbage. Allowance −1 MiB / +2 MiB for JVM
>   drift between two full-GC histograms (class loading, map-table resizes, logging objects); the histogram itself is exact
>   to the byte for live objects.
> - **U2a:** staged after the first fill 64; batch 64; `ramCache` after the take 64 with the queue empty (0); after the refill
>   `ramCache` 128 = 2Q (≤ T·(2Q + 1) = 129) with the queue 64; after `doDrain` `ramCache` 64, queue 64, `backingMap` 64.
> - **U2b:** live `RAMQueueEntry` peak − H0 = 128, after − H0 = 64.
> - **U2c / U2d:** retained heap at the peak ∈ [128 × 65,552 − 1 MiB, 128 × 67,000 + 2 MiB]; after the drain
>   ∈ [64 × 65,552 − 1 MiB, 64 × 67,000 + 2 MiB] (the drained blocks are now in the 64-MiB direct-memory engine; their
>   `BucketEntry` and `blocksByHFile` objects, ≈ 64 × 0.2 KB, are inside the allowance).
> - **Recorded only (no band):** `[B` deltas, attempts, the warm-up arm, `heapSize()/S`, `failedInserts` and `realCacheSize` in U2,
>   the number of DEBUG `Failed to insert block` lines (`:626`), upstream `TestBucketWriterThread`.
>
> Rows (they replace the verdict mapping of the B2g table; the filed rows keep their meaning):
> | Readings | Verdict |
> |---|---|
> | U-V, U1a–U1e (all five arms), U2a–U2d hold | **Confirmed — caps** |
> | `staged` or `queued` > S in any arm, or U2 `ramCache` > T·(2Q + 1) | **Refuted — does not cap** (cap not enforced) |
> | `staged` equal at all four T = 3 values of Q | **Refuted** (not governed by Q) |
> | a U1e or U2c reading > 2 × its band's upper bound (counter capped, heap grows) | **Refuted — does not cap** |
> | dTotal(3, 256) < dTotal(3, 16) + 0.5 × 720 × 65,552 (retained heap flat across Q while the count scales) | **Refuted** (memory claim wrong; the filed "flat" row) |
> | count bands (U1a–U1d, U2a–U2b) hold, a heap band (U1e, U2c, U2d) missed without a refute threshold | **Partial — caps** |
> | a count band missed with no refute condition | **Not confirmed** |
> | U-V fails (limit not reached: the filed "fill bug" row; or a surefire error) | **Invalid / Not confirmed** |

""")

ins_before("**B3c. Workload.**", """> **A4 (2026-12-08, stage-4 audit; amends B3a, B3b and B4).**
> - Node `pc75`; every path of B3a moves into the run folder: `$RUN/cluster/{hbase, conf, data/{root,wal,tmp,zk,bc}, out/<arm>, pids}`.
> - **No build**: `$RUN/cluster/hbase` is a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7`
>   (`-Dhadoop.profile=3.0`, environment.md §3). The filed `mvn clean install` would overwrite the shared `~/.m2` artifacts.
> - `hbase-env.sh`: `HBASE_OPTS="-XX:+UseG1GC"` set explicitly (with `HBASE_OPTS` unset `bin/hbase` adds
>   `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the filed `-XX:+UseG1GC` of the RegionServer); `HBASE_HEAPSIZE=1G`
>   for master, ZooKeeper and the PE clients (the shipped default is 30 GiB per JVM); `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g
>   -XX:+UseG1GC -javaagent:<byteman.jar>=script:<stall.btm>"` plus a GC log (the later `-Xmx4g` wins); `HBASE_CLASSPATH` =
>   `o38-hold.jar`; **no JDWP agent**.
> - `hbase-site.xml` as filed (ioengine `file:$RUN/cluster/data/bc/bucketcache.data`, size 4096, writer threads 3, Q, allocator
>   pool disabled, `hfile.block.cache.size` 0.2), plus `hbase.zookeeper.quorum=localhost`, `hbase.wal.provider=filesystem`,
>   `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy`, and `hbase.regionserver.compaction.enabled` true for the
>   load, false in every read arm (the same six HFiles in every arm).
> - Daemons: `hbase-daemon.sh start zookeeper|master|regionserver`; stop with `hbase master stop --shutDownCluster` and
>   `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (`start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on
>   these nodes); processes checked with `ps`, not `jps`.
> - **Writer stall: the jdb suspension of B3b and B3e steps 3.2–3.3/3.7 is replaced** (runbook defect found from source before
>   any reading). A writer suspended over JDWP while parked in `ArrayBlockingQueue.take` (`notEmpty.await()`) is moved to the
>   queue lock's wait queue by the first `offer` (`enqueue` signals `notEmpty` on every insert); once at the head of that
>   `ReentrantLock` queue it is unparked but cannot run, and any RPC handler that then misses the non-fair CAS on that lock
>   (`offer` takes the lock even when the queue is full) queues behind it and is never unparked until the writer runs. With 16
>   reader threads making ~10^6 offers on 3 locks, handlers would be lost one by one until the RegionServer stops serving. The
>   stall is therefore the one order 37 used on this node: a Byteman 4.0.20 rule (`harness/stall.btm.in`) calls
>   `o38.Hold.hold(flag, entries)` at `BucketCache.doDrain` entry; while the flag file exists the writer sleeps there, holding
>   the batch it took (still in `ramCache`), outside any lock; the flag is removed to resume (≤ 0.2 s). Like the filed
>   suspension it acts on the consumer only, not on the checked code (`:609-631`). Consequence for the prediction (A6): each
>   writer holds ≥ 1 entry once its queue gets its first offer, so the staged count at the limit is T·Q plus the held batches,
>   in [T·Q + T, T·(2Q + 1)] (the bound of section A3 \"Mechanism\", step 7), not exactly 3Q. The optional cgroup natural-lag variant is not run.
> - Instrument checks before the freeze: `cluster-run.sh precheck` (distribution copy, Hold jar, Byteman jar, rule, conf;
>   `run1/cluster/cluster-run-precheck.log`) and `instcheck` (empty instance, Q = 64, one-row table `T0`: rule active, flag →
>   `HOLD begin`, histogram `RAMQueueEntry` 0 → 1, flag removed → `HOLD end`, `l2CacheSize` 0 → 5,120;
>   `run1/cluster/cluster-run-instcheck.log`). Script: `harness/cluster-run.sh` (`precheck | instcheck | load | arms`).

""")

ins_before("**B3f. Predictions.**", """> **A5 (2026-12-08; amends B3c, B3d and B3e).**
> - **Load (once, as filed):** `hbase pe --nomapred --rows=500000 --presplit=6 --valueSize=1000 sequentialWrite 4`, plus
>   `--compress=NONE --blockEncoding=NONE` (the defaults, made explicit) and `--splitPolicy=…DisabledRegionSplitPolicy`; `flush`,
>   `major_compact`, wait until `compaction_state` is `NONE` and the table has 6 store files; HFile trailers recorded; stop.
>   Arithmetic: 2,000,000 rows × ≈ 1.1 KB ≈ 2.2 GB in ≈ 34,000 64-KiB blocks; the reads cover rows [0, 1.6 M) ≈ 27,000 distinct
>   blocks ≈ 9,000 per queue > Q + 1 = 4,097; the largest staged set T·(2Q + 1) × 67 KB ≈ 1.65 GB < the 4-GiB heap; disk < 12 GB
>   of 691 GB free.
> - **Each arm** — Q16, Q64, Q1024, Q4096 stalled and CTL4096 without stall (filed step 4) — is a full restart (filed: RS
>   restart) with a fresh bucket-cache file and compactions off: wait for 8 regions (6 + `hbase:meta` + `hbase:namespace`);
>   validity (RS command line, the `Started bucket cache; ioengine=file:… writerThreadNum=3, writerQLen=<Q>` line, the knob in
>   `/conf`); a **discarded warm-up read** `pe --nomapred --rows=2000 randomRead 1` with the flag absent (loads index/bloom blocks
>   into L1 and first-use state before the baseline); idle 20 s (JMX values are cached ≈ 10 s); B0 (JMX) and H0 (histogram);
>   stalled arms: touch the flag; the filed read `pe --nomapred --rows=100000 randomRead 16`; a histogram every 30 s while it
>   runs (filed sampling, `mid<k>`); idle 20 s; S_end (JMX), Hend1 and Hend2 (two histograms 5 s apart), S_end2; stalled arms:
>   remove the flag (filed "resume"), wait 60 s, S_drain and Hdrain; stop. JMX is also sampled every 1 s (`samples.txt`).
> - **Histogram** = `jcmd <rs> GC.run` twice, then `GC.class_histogram` (live objects after a full GC; TLAB-free): `Total`,
>   `[B` bytes, `RAMQueueEntry` instances (`rqe`). It replaces `GC.heap_info` / `jstat` old-gen readings, which are not banded.
>   JMX (`Hadoop:service=HBase,name=RegionServer,sub=Server`): `blockCacheFailedInsertionCount`, `l2CacheCount`, `l2CacheSize`,
>   `l2CacheMissCount`, `l2CacheEvictionCount`, `regionCount`.
> - Script: `harness/cluster-run.sh load`, then `harness/cluster-run.sh arms`.

""")

ins_before("**B3h. Controls.**", """> **A6 (2026-12-08; amends B3f and B3g: frozen cluster bands and rows).** T = 3; per stalled arm Q ∈ {16, 64, 1024, 4096}:
> - **C-V (validity):** the `writerQLen=<Q>` line and `/conf` value = Q; file engine; `-Xmx4g` and the Byteman agent on the RS
>   command line; 16 × `Finished … for 100000 rows` and PE rc 0; 8 regions; 6 store files before and after the arm; stalled
>   arms: exactly 3 `HOLD begin` lines from 3 distinct writer threads and `l2CacheSize` equal at B0 and S_end (nothing written
>   while held); control: no `HOLD begin`.
> - **C1 (cap):** every histogram `rqe` during and after the read (mid*, Hend1, Hend2) ≤ T·(2Q + 1) = 99 / 387 / 6,147 / 24,579.
> - **C2 (at the limit):** Hend1 and Hend2 `rqe` ∈ [T·Q + T, T·(2Q + 1)] = [51, 99] / [195, 387] / [3,075, 6,147] / [12,291, 24,579]
>   (replaces "= 3Q" of B3f; A4).
> - **C3 (disallow branch):** `blockCacheFailedInsertionCount` S_end − B0 ≥ 1,000 (B3f "≫ 3Q").
> - **C4 (staged memory):** histogram `Total` rise (the lower of Hend1/Hend2 minus H0) ∈ [rqe × 65,000 − 24 MiB,
>   rqe × 68,000 + 40 MiB]. Copies counted from source: with the allocator pool disabled the block is read into one heap array
>   (on-disk block with header, checksums, plus the next block's header); `unpack` returns the same block (no compression) and
>   `BlockCacheUtil.getBlockForCaching` (`:276-293`) wraps the same buffer (`shared = !hasArray()` = false), so one array per
>   staged block (≈ 65.6–66.9 KB for 64-KiB blocks of ≈ 1-KB cells) plus ≈ 0.4–0.8 KB of objects; a rejected block's array is
>   freed when its RPC ends; no `backingMap` entry is created while the writers are held. Allowance −24 MiB / +40 MiB: L1
>   index/bloom blocks loaded after the warm-up, RPC/Netty and metrics objects, JVM drift between full-GC histograms.
> - **C5 (resume control):** Hdrain `rqe` ≤ 3.
> - **C6 (no-stall control, CTL4096):** every `rqe` reading ≤ T·(2Q + 1) = 24,579, and Hend1/Hend2 `rqe` ≤ 3.
> - **Recorded only (no band):** in the control, failed insertions and `l2CacheCount` (C7: failures > 0 there would be the filed
>   natural-lag row, the file engine's `fsync` on this node's rotational disk lagging the readers, not a band); `[B` rise; the
>   Hdrain heap; misses; GC log; the 5-min BucketCache stats line.
>
> Rows (they replace the verdict mapping of the B3g table; the filed rows keep their meaning):
> | Readings | Verdict |
> |---|---|
> | C-V and C1–C6 hold at every arm | **Confirmed — caps** (filed row 1, with 3Q read as [3Q + 3, 3(2Q + 1)]) |
> | any `rqe` > T·(2Q + 1) (stalled or control) | **Refuted — does not cap** (filed row 2) |
> | Hend `rqe` at Q = 4096 ≤ 1.1 × Hend `rqe` at Q = 16 | **Refuted** (filed row 3: not governed by Q) |
> | a C4 rise > 2 × its upper bound | **Refuted — does not cap** (counter capped, heap grows) |
> | C2 and C3 both missed in an arm | **Not confirmed** (filed row 4: limit not reached) |
> | C1–C3 hold, C4, C5 or C6 missed without a refute threshold | **Partial — caps** (filed row 5 when C4 misses low) |
> | C2 or C3 missed alone | **Not confirmed** |
> | C-V fails | **Invalid / Not confirmed** |

""")

a = "- Suspended writers: always `resume` and `quit` jdb before stopping HBase (shutdown joins the\n  writer threads)."
assert s.count(a) == 1
s = s.replace(a, a + "\n  *(A4, 2026-12-08: no jdb; the Byteman hold ends ≤ 0.2 s after the flag file is removed, and every arm's stop removes the\n  flag first.)*")
a = "- Remove `/mydata/wq-s4` and `/mydata/wq-unit` when done (after saving `out/`)."
assert s.count(a) == 1
s = s.replace(a, a + "\n  *(A1/A4, 2026-12-08: the run folder `$RUN` is trimmed instead: source copy, distribution copy, data and bucket-cache\n  file removed; logs, conf, harness and readings kept.)*")
open(p, 'w').write(s)
print('ok')
