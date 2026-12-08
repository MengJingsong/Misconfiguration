#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A5 (2026-12-08) into case-amended.md, each next to the text it changes.
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()
RUN = '/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-run1'

A1_UNIT = f"""
> **A1 (stage-4 audit, 2026-12-08) — unit environment and commands (replaces the B2a copy, build and run lines).** Node
> `pc75`, run folder `$R` = `{RUN}`. Source: `copy-source.sh pc75:$R/src` (the repository's `systems/hbase/source/`,
> `rel/2.6.7`). No `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which are already there from the
> node build). The probe goes to `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/` and runs
> with Maven online: `mvn -B -pl hbase-server test -Dtest=TestBucketCacheWriterQueueCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g` (`harness/unit-run.sh run`; the
> surefire fork gets `-enableassertions -Xmx3g -Xms1000m`, Parallel GC, from `hbase-surefire.argLine`, `pom.xml:728-743`).
> Then the upstream `TestBucketWriterThread` runs the same way as a regression check (recorded only). Verdicts are read
> from surefire counts and the printed lines, not from Maven's exit code.
"""

A2_UNIT = """
> **A2 (stage-4 audit, 2026-12-08) — unit harness (replaces the B2e sketch's structure; the tests, Q values, N and the
> HeldBC class are unchanged).**
> - **One ordered `@Test`** (JUnit 5 does not order methods): a discarded **warm-up arm** (test 1 at Q = 64, printed
>   `arm=warmup`, never banded), then test 1 at Q = 16, 64, 1024, 4096, test 2 (Q = 256), test 3 (Q = 16, wait 100 ms,
>   N = T·Q + 30 = 78), test 4 (Q = 1024, N = 768). After each `shutdown()` the test sleeps 2 s (the non-persistent
>   cache's cleanup thread clears queues and `ramCache` asynchronously, `BucketCache.java:1846-1877`).
> - **Exact per-queue prediction.** Before each offer the test computes the block's writer queue with the source's own
>   rule (`BucketCache.java:612`: `(key.hashCode() & 0x7FFFFFFF) % T`) and counts n_i offers per queue. With no drain,
>   `ArrayBlockingQueue.offer` admits exactly the first Q offers to queue i, so the expected staged count is
>   Σ_i min(Q, n_i), and the expected `heapSize()` is the sum of `heapSize()` of exactly those blocks. This replaces
>   "≈ 4Q per queue" and makes the B2g row "uneven hashing" unnecessary (it is kept as a validity check: every n_i > Q).
> - **Retained heap, TLAB-free.** `deltaHeap` is read from this JVM's own `jcmd GC.class_histogram` (live objects, a
>   forced full GC) after `runFinalization()` + `gc()` twice: Total bytes, `[B` bytes and the live count of
>   `BucketCache$RAMQueueEntry`, H0 right after cache construction, H1 after the offers (the test keeps no block
>   reference). This replaces `MemoryMXBean…getUsed()` (TLAB-granular; stage-4 lessons of orders 16 and 26).
> - The test asserts nothing; it prints one `O37-U1`/`U2`/`U3`/`U4` line per arm and `analyze.py` applies the bands of A3.
> - Test 2 prints the staged count while gated, the queue sizes right after the writers took their batches, and the
>   time to an empty `ramCache` after the gate opens.
"""

A3_UNIT = """
> **A3 (stage-4 audit, 2026-12-08) — unit predictions as exact bands, and the readings table restated (replaces the "≈"
> values of B2f and the rows of B2g; the claim B1 is unchanged).** T = 3; generated blocks are 64 KiB heap blocks.
>
> **Retained copies counted from source.** Each admitted block is held once: `RAMQueueEntry` → the offered `HFileBlock`
> (`BucketCache.java:600-601`, no copy) → its `SingleByteBuff`/`HeapByteBuffer` → one `byte[65536]` (65,552 B with the
> array header; `CacheTestUtils.java:309`), plus the `BlockCacheKey` and its random-long `String` name, the `HFileContext`,
> the `ramCache` `ConcurrentHashMap` node and the queue slot (the `ArrayBlockingQueue` array is preallocated at
> construction, before H0). Rejected blocks are removed from `ramCache` (`:625-628`) and are garbage. So the live heap per
> staged block is ≥ 65,552 B and, with all the small objects (≈ 0.4–0.8 KB), ≤ 67,000 B. Instrument allowance: the
> histogram is exact to the byte for live objects, but other live state moves between H0 and H1 (map tables, stats,
> class metadata objects): −1 MiB / +2 MiB.
>
> | Band | Test | Quantity | Frozen band |
> |---|---|---|---|
> | U-V | all | validity | `O37-ENV` printed; surefire `Tests run: 1, Failures: 0, Errors: 0`; in test 1 every queue got n_i > Q offers (the limit is driven past at every Q) |
> | U1a | 1, each Q ∈ {16, 64, 1024, 4096} | staged | per-queue sizes = per-queue min(Q, n_i) exactly; queued = `ramCache` size = `getBlockCount()` = Σ min(Q, n_i) (= T·Q = 48 / 192 / 3,072 / 12,288 when every n_i > Q) |
> | U1b | 1 | rejected | `failedInserts` = N − Σ min(Q, n_i) exactly (N = 4·T·Q + 64 = 256 / 832 / 12,352 / 49,216) |
> | U1c | 1 | accounted bytes | `heapSize()` = Σ `heapSize()` of the admitted blocks, exactly |
> | U1d | 1 | live staged objects | live `RAMQueueEntry` H1 − H0 = Σ min(Q, n_i) exactly |
> | U1e | 1 | retained heap | histogram Total H1 − H0 ∈ [S × 65,552 − 1 MiB, S × 67,000 + 2 MiB], S = Σ min(Q, n_i) |
> | U2 | 2, Q = 256 | in-flight batch | queues empty after the writers' take; staged while gated = exp1 + exp2 exactly (= 2·T·Q = 1,536 when every n_i > Q) and ≤ T·(2Q + 1) = 1,539; queued while gated = exp2; `ramCache` empty within 30 s of opening the gate |
> | U3 | 3, Q = 16, wait 100 ms | wait path | per-queue sizes = min(16, n_i); staged = Σ min(16, n_i); failed = 78 − staged; elapsed ∈ [failed × 100 − 50, failed × 100 + 5,000] ms |
> | U4 | 4, Q = 1024, N = 768 | below the limit | staged = 768, failed = 0, `heapSize()` = Σ `heapSize()` of the 768 blocks |
>
> Recorded only (no band): the warm-up arm; `[B` deltas; per-arm offer time; test 2's `heapSize`, `blockCount` and
> `realCacheSize` after the drain; the upstream `TestBucketWriterThread` result.
>
> | Observation (unit, as amended) | Verdict |
> |---|---|
> | U-V holds and U1–U4 all hold: staged = Σ min(Q, n_i) (= T·Q) at every Q, the rest rejected, live entries and retained heap follow the staged count and so scale with Q | **Confirmed — caps** |
> | staged > Σ min(Q, n_i) in test 1 or 3, or staged while gated > T·(2Q + 1) in test 2 | **Refuted — does not cap** (something stages blocks beyond the queue capacity) |
> | staged the same for all four Q | **Refuted — does not cap** (Q does not govern staging) |
> | the count bands (U1a, U1b, U1d, U2 counts, U3 counts, U4 counts) hold but U1e's retained heap exceeds 2 × its upper bound at some Q | **Refuted — does not cap** (counter capped, real resource grows) |
> | the count bands hold, and another band (U1c, U1e within 2 × its upper bound, U3 elapsed, U2 drain time) is missed | **Partial — caps** (does not settle the tier, 2026-12-07 tier rule) |
> | U-V fails (some n_i ≤ Q, the test did not run, or it errored) | **Not confirmed** / **Invalid** (harness error) |
"""

A1_CLUSTER = f"""
> **A1 (stage-4 audit, 2026-12-08) — cluster environment (replaces the B3a build, start/stop and `jps` lines; values in the
> tables are unchanged unless named).** Node `pc75`, run folder `$R` = `{RUN}`, `$RUN` in this section = `$R/cluster`.
> - **No build.** The node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with
>   `-Dhadoop.profile=3.0`) is copied to `$R/cluster/hbase` (`harness/cluster-run.sh precheck`); the filed full
>   `mvn clean install` would overwrite the shared `~/.m2`.
> - **Daemons** start and stop with `hbase-daemon.sh` (zookeeper, master, regionserver; `hbase master stop
>   --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`), waiting for each JVM pid: `start-hbase.sh`/`stop-hbase.sh`
>   ssh to localhost, which fails on these nodes. `jps` is replaced by `ps -eo user,pid,comm | awk '$3=="java"'`.
> - `HBASE_OPTS="-XX:+UseG1GC"` is set explicitly (with `HBASE_OPTS` unset, `bin/hbase:160-170` adds CMS on JDK 8, which
>   conflicts with the RegionServer's G1); conf in `$R/cluster/conf` (`HBASE_CONF_DIR`), logs and pids per arm under
>   `$R/cluster/out/<arm>/`; `hbase.wal.dir` on the local FS with `hbase.wal.provider=filesystem`;
>   `hbase.zookeeper.quorum=localhost`; default ports (checked free).
> - **Byteman**: the 4.0.20 agent jar already in the node's `~/.m2` (`org/jboss/byteman/byteman/4.0.20`, copied to
>   `$R/cluster/byteman/byteman.jar`) instead of downloading 4.0.23; 4.0.20 supports JDK 8, and the rule uses only
>   `AT ENTRY` and a static call.
> - `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` (PE `--splitPolicy` for the table) so the six
>   pre-split regions do not split at 256 MiB during the load; `hbase.regionserver.compaction.enabled=false` in the read
>   arms, so every arm reads the same six HFiles.
"""

A4_STALL = """
> **A4 (stage-4 audit, 2026-12-08) — the writer stall (replaces `stall.btm`'s fixed `Thread.sleep(300000L)`).** The rule
> calls a helper instead of sleeping a fixed time:
> ```
> RULE o37 hold BucketCache writer while the stall flag exists
> CLASS org.apache.hadoop.hbase.io.hfile.bucket.BucketCache
> METHOD doDrain
> AT ENTRY
> IF true
> DO o37.Hold.hold("<$R>/cluster/stall.flag", $1.size())
> ENDRULE
> ```
> `o37.Hold.hold` (`harness/Hold.java`, jar on the RegionServer classpath via `HBASE_CLASSPATH`) sleeps in 200-ms steps
> while the flag file exists and returns ≤ 0.2 s after it is removed, or on interrupt (shutdown). It prints to the
> RegionServer's `.out` file `HOLD first-call` (the rule is active), `HOLD begin entries=<batch size>` and `HOLD end`
> per writer thread. It only delays the consumer at `doDrain` entry, as filed (B3h); the held batch is the writer's
> receptacle, which stays in `ramCache`. Reason: the filed 300-s sleep ties the stall to the first drain after the flag is
> set and would end mid-workload if a read lasts longer; the helper makes the stall exactly the flag's lifetime and the
> drain observable at once. Checked before the freeze on an empty instance (`run1/cluster/instcheck/`).
"""

A5_PROC = """
> **A5 (stage-4 audit, 2026-12-08) — procedure as run (replaces B3e steps 1–5 and the sampling of B3d; the workload sizes
> of B3c are unchanged).** `harness/cluster-run.sh load`, then `arms`:
> 1. **Load** (Q = 64, flag absent): `hbase pe --nomapred --size=2 --presplit=6 --compress=NONE --blockEncoding=NONE
>    --splitPolicy=…DisabledRegionSplitPolicy sequentialWrite 4`; `flush 'TestTable'`; `major_compact 'TestTable'`;
>    poll `compaction_state` every 20 s until `NONE` with 6 store files; HFile trailers (`hbase hfile -m`); stop.
> 2. **Arms** Q64, Q1024, Q4096 (stalled) and CTL4096 (Q = 4096, no stall, the B3e step-4 control), each from a full
>    restart with the knob in `hbase-site.xml`:
>    1. wait for 8 regions online (6 + `hbase:meta` + `hbase:namespace`); record the RS command line, the
>       `writerQLen=` log line (`BucketCache.java:389-392`) and the knob in `/conf`;
>    2. **warm-up** (discarded, flag absent): `hbase pe --nomapred --size=2 --rows=2000 randomRead 1` — loads the index
>       and bloom blocks into L1 and settles the fresh JVM (stage-4 lesson of orders 2/7: a fresh JVM's first baseline
>       carries 8–18 MB freed later); its blocks drain to the IO engine; idle 20 s;
>    3. **baseline** B0 (JMX) and H0 (`jcmd GC.run` twice, then `jcmd GC.class_histogram`: Total, `[B`, live
>       `BucketCache$RAMQueueEntry` count); a 1-s JMX sampler runs from here to the end of the arm;
>    4. stalled arms: `touch` the flag; then the filed read `hbase pe --nomapred --size=2 --rows=10000 randomRead 8` in
>       the background, a histogram every 15 s while it runs (`mid1`, `mid2`, …);
>    5. idle 20 s after PE ends (JMX values are cached 10 s); S_end (JMX) and two histograms Hend1, Hend2 5 s apart;
>    6. stalled arms: remove the flag, wait 60 s, S_drain (JMX) and Hdrain;
>    7. collect the `O37 HOLD` lines and ERROR count; stop all daemons and wait for their pids.
> The filed "30 s / 60 s" samples become the 15-s `mid` histograms; `jmap -histo:live` becomes `jcmd GC.class_histogram`
> (the same live histogram, JDK 8 `jcmd`), which also gives heap-after-GC (its Total), so `GC.heap_info` is not used.
"""

A4_CLUSTER_BANDS = """
> **A4 (stage-4 audit, 2026-12-08), continued — cluster predictions as bands, and the readings table restated (replaces
> the "typically ≈" values of B3f and the rows of B3g; the claim B1 is unchanged).** T = 3. "rqe" = live
> `BucketCache$RAMQueueEntry` instances in a histogram (exact count of staged blocks: queued + held batches).
>
> **Retained copies counted from source.** With the pool disabled, a missed data block is read into one heap `byte[]` of
> on-disk size with header + the next block's header (`HFileBlock.readBlockData`; ≈ 65.6–66.8 KB for a 64-KiB block of
> ~1.06-KB PE cells plus checksums); `unpack` returns the same block (no compression, `HFileBlock.java:633-639`) and
> `BlockCacheUtil.getBlockForCaching` (`:276-293`) wraps the **same** buffer (`shared = !hasArray() = false`): no copy.
> Per staged block: that array + the cached `HFileBlock`, its `HFileContext` clone, `SingleByteBuff`/`HeapByteBuffer`
> duplicate and `RefCnt`, the `RAMQueueEntry`, the `BlockCacheKey` (name `String` shared) and the `ramCache` node
> (≈ 0.4–0.8 KB). Band per staged block: [65,000, 68,000] B. Other heap between H0 and Hend: L1 index/bloom blocks
> (loaded by the warm-up), RPC buffers, JVM drift (≤ 18 MB seen in earlier HBase cases): allowance −24 MiB / +40 MiB.
>
> | Band | Arms | Quantity | Frozen band |
> |---|---|---|---|
> | C-V | all | validity | RS log `writerThreadNum=3, writerQLen=<Q>`; `/conf` shows Q; RS `-Xmx4g` and the Byteman agent on its command line; 8 regions; PE read exit 0 with 8 `Finished class … over 10000 rows`; stalled arms: 3 `HOLD begin` lines (writer threads 0, 1, 2) after the flag and `l2CacheSize` at S_end = at B0 (nothing written while held); control: no `HOLD begin`; 6 store files before and after |
> | C1 | Q64, Q1024, Q4096 | cap | every stalled histogram (each `mid`, Hend1, Hend2): rqe ≤ T·(2Q + 1) = 387 / 6,147 / 24,579 |
> | C2 | Q64, Q1024, Q4096 | at the limit | Hend1 and Hend2: rqe ∈ [T·Q + T, T·(2Q + 1)] = [195, 387] / [3,075, 6,147] / [12,291, 24,579] (each queue full, each writer holding a batch of ≥ 1) |
> | C3 | Q64, Q1024, Q4096 | disallow | `blockCacheFailedInsertionCount` S_end − B0 ≥ 1,000 |
> | C4 | Q64, Q1024, Q4096 | staged memory | Hend Total − H0 Total ∈ [rqe × 65,000 − 24 MiB, rqe × 68,000 + 40 MiB], Hend = the lower-Total of Hend1/Hend2, rqe its count |
> | C5 | Q64, Q1024, Q4096 | drain | Hdrain rqe ≤ 3 |
> | C6 | CTL4096 | control, no stall | every histogram (each `mid`, Hend1, Hend2) rqe ≤ 1,229 (0.1 · T·Q) |
> | C7 | CTL4096 | control, no stall | `blockCacheFailedInsertionCount` S_end − B0 ≤ 100 |
>
> Recorded only (no band): `l2CacheCount` S_end − B0 (expected = rqe while held, the admission counter `:630`); the exact
> decomposition rqe = T·Q + Σ `HOLD begin entries`; `l2CacheSize` growth after the drain; `[B` deltas; Hdrain Total;
> l2 hit/miss counts; PE throughput; the 1-s samples.
>
> | Observation (cluster, as amended) | Verdict |
> |---|---|
> | C-V holds and C1–C7 hold at every arm: the staged count sits in [T·Q + T, T·(2Q + 1)] and rises with Q, failed inserts rise, the heap rise is the staged blocks, staging ends when the writers drain, and stays far below T·Q without a stall | **Confirmed — caps** |
> | rqe > T·(2Q + 1) in any stalled histogram | **Refuted — does not cap** (staged blocks exceed the cap) |
> | Hend rqe at Q = 4096 within 10 % of Q = 64 | **Refuted — does not cap** (Q does not govern staged memory) |
> | C1 and C2 hold but the heap rise exceeds 2 × C4's upper bound at some Q | **Refuted — does not cap** (count capped, real memory grows) |
> | C2's lower bound missed with C3 < 1,000, or the stall not active (no `HOLD begin`, `l2CacheSize` grew) | **Not confirmed** (limit not reached) |
> | C1 and C2 hold at every Q, and another band (C3, C4 within 2 × its upper bound, C5, C6, C7) is missed | **Partial — caps** (does not settle the tier) |
> | C-V fails (wrong Q, a daemon down, PE errors) | **Invalid** |
"""

def insert_after(text, anchor, block):
    i = text.find(anchor)
    if i < 0:
        sys.exit('anchor not found: ' + anchor[:60])
    j = text.find('\n', i + len(anchor) - 1)
    # insert after the end of the paragraph/list that starts at anchor: next blank line
    k = text.find('\n\n', i)
    return text[:k + 1] + block + text[k + 1:]

s = insert_after(s, '**B2a. Environment and build.**', A1_UNIT)
s = insert_after(s, '   `print` writes the B2d line to stdout.', A2_UNIT)
s = insert_after(s, '| test 2 does not drain to 0 |', A3_UNIT)
s = insert_after(s, '- Ports 2181, 16000, 16010, 16020, 16030 must be free', A1_CLUSTER + A4_STALL)
s = insert_after(s, '5. Stop HBase and clean up (B4).', A5_PROC)
s = insert_after(s, '| Heap rise ≫ count × 66 KiB |', A4_CLUSTER_BANDS)
s = s.replace('| Pinned source | `rel/2.6.7` |',
              '| Pinned source | `rel/2.6.7` |\n| Stage-4 amendments | A1–A5, 2026-12-08 (stage-4 audit, before any reading), next to the text they change |', 1)
open(dst, 'w').write(s)
print('written', dst)
