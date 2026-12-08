#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A5 (2026-12-08) into case-amended.md, each next to the text it changes.
Usage: amend.py <case-amended.md> (run once, on the untouched copy of the filed case file)."""
import sys
p = sys.argv[1]
s = open(p).read()
R = '/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1'
HN = '`../../../stage4-runtime-verification/jingsong/harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/`'

A1 = f"""
> **A1 (stage-4 audit, 2026-12-08) — environment, build and commands, both tiers (replaces the build commands of B2a and
> B3a, the start/stop commands of B3e steps 2–5 and B4's `jps`; no prediction changes).** Node `pc75`, run folder
> `R={R}`, harness {HN}.
> - **Unit:** the source copy is `copy-source.sh pc75:$R/src` (the pinned `rel/2.6.7`), with only the probe class added.
>   No `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which already hold every module): the run is
>   `mvn -B -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false
>   -Dsurefire.failIfNoSpecifiedTests=false` (online), then the same for the upstream `TestTinyLfuBlockCache`, from
>   `unit-run.sh run`; B2e step 4's cleanup is part of it. Surefire fork JVM: `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`,
>   Parallel GC on JDK 8); the test prints its GC, heap max and arguments (`O34-ENV`).
> - **Cluster:** no build; the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, 2026-12-07) is copied to
>   `$R/cluster/hbase` and run with `HBASE_CONF_DIR=$R/cluster/conf`, logs and pids under `$R/cluster/`, data under
>   `$R/cluster/data` (local disk). `hbase-env.sh` as B3a (`HBASE_HEAPSIZE=1G`, `HBASE_MANAGES_ZK=true`,
>   `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"` plus a GC log) **and `HBASE_OPTS=-XX:+UseG1GC`** (with `HBASE_OPTS`
>   unset, `bin/hbase` adds CMS on JDK 8, which conflicts with the RegionServer's G1). `hbase-site.xml` as B3a, with
>   `hbase.zookeeper.quorum=localhost`, `hbase.wal.provider=filesystem` and the keys of A5. Daemons start with
>   `hbase-daemon.sh start zookeeper|master|regionserver` and stop with `hbase master stop --shutDownCluster` and
>   `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so `start-hbase.sh` /
>   `stop-hbase.sh` do not work in this mode). Leftover check: `ps -eo user,pid,comm | awk '$3=="java"'` (not `jps`) and no
>   listener on 2181/16000/16010/16020/16030. `JAVA_HOME` = JDK 8, `hadoop` off `PATH`. All from `cluster-run.sh`.
"""

A2 = """
> **A2 (stage-4 audit, 2026-12-08) — unit procedure and heap instrument (replaces B2e step 1's two `@Test` methods and adds a
> real-heap observable to B2d; the knobs and workload of B2b/B2c are unchanged).** `TestTinyLfuMaxBlockSizeProbe` has **one**
> `@Test` (`probe`), because JUnit 5 does not order methods. It runs, in this order: Part 1 for L = 524288, 1048576, 4194304,
> unset; the B2h positive control (maxSize 8 MiB, L 4 MiB); it writes the Part-2 HFile once (`row%06d`, family `f`, qualifier
> `q`, ts 1000, values from `new Random(34)`); then Part 2 for a **discarded warm-up arm** (L = 4 MiB, a fresh cache and reader)
> followed by L = 524288, 1048576, 4194304, unset. Each Part-2 arm: fresh 64 MiB cache (4-arg `Configuration` constructor,
> `Runnable::run`), `CacheConfig(conf, null, cache, ByteBuffAllocator.HEAP)`, reader opened; **H0**; read pass 1 (each block
> released right after its `heapSize()`, offset and type are recorded; no block reference kept); `cleanUp()`; **H1**; cache
> readings and `containsBlock` per offset; read pass 2; hits and failed inserts again. One `O34-P1` / `O34-PC` / `O34-P2` line
> per arm and one `O34-BLOCKS` line (type:offset:heapSize:cached per block).
> - **Heap instrument (added):** live heap = the `Total` of the JVM's own `jcmd <pid> GC.class_histogram` (live objects, a
>   forced full GC; JDK-8 `jcmd`), each preceded by 2 × (`System.runFinalization()`, `System.gc()`). It is TLAB-free
>   (`MemoryMXBean` used after `System.gc()` counts the reading thread's TLAB; orders 16, 26). dLive = H1 − H0, with the reader
>   open in both readings, so only what the first pass left reachable is counted. The `[B` row is recorded too.
> - The B2f relations are **not** asserted in the test; `analyze.py unit` applies them (A3) to the printed lines, so a miss
>   does not stop later arms. The test fails only on an exception. `analyze.py` was checked on synthetic known-answer inputs
>   before the freeze (pass, refute, not-confirmed and invalid inputs give the four verdicts, both tiers).
"""

A3 = """
> **A3 (stage-4 audit, 2026-12-08) — unit bands, retained copies, allowances and verdict words (makes the "≈" values of
> B2f exact and adds the heap band; no B2g row changes meaning).**
> *Retained copies counted from source.* Part 2 reads with a heap allocator and no combined cache, so `readBlockData` reads
> into one heap buffer (`HFileReaderImpl.shouldUseHeap`, `:1312-1327`), `unpack` of an uncompressed block returns the same
> block, and `BlockCacheUtil.getBlockForCaching` (`BlockCacheUtil.java:276-293`) wraps **the same** buffer in a new
> `HFileBlock` with a cloned `HFileContext` and `shared = !hasArray()` = false; `cacheBlock` therefore retains that block
> (`asReferencedHeapBlock` → `retain()`, `TinyLfuBlockCache.java:215-224`), no deep clone. So each admitted block holds
> exactly **one** byte array of the buffer's capacity (header + data + checksums + the next block's header), which
> `heapSize()` counts (`HFileBlock.java:719-727`) together with the block object, its `ByteBuff` and `HFileContext`. Not
> counted: the `BlockCacheKey` (its name string is the reader's) and the Caffeine node and table slot, ≈ 150 B per entry
> (< 3 KB for 19 entries). A rejected block is released by the test and is garbage. Cache-wide structures (table pre-sized to
> ceil(1.2 × 64 MiB / 1 MiB) = 77, frequency sketch, buffers) exist before H0 or are < 64 KB. *Instrument allowance:*
> ±1 MiB on dLive (histogram reading after the warm-up arm; the order-32 readings agreed within 1 %). Part 1's items carry no
> bytes (an `int` field), so Part 1 is read on the operand only.
> *Bands* (`analyze.py unit`; kinds: V validity, R the "claim is wrong" rows of B2f/B2g, B band, C control):
> - Validity [V]: `O34-ENV` and `O34-DONE` lines; four P1 lines, one PC line, five P2 lines; per P2 arm 19 blocks, all
>   DATA, 18 full blocks with `heapSize` in (1,048,576, 1,200,000) and the last one < 524,288 (filed B2f); H0, H1 > 0.
> - Part 1, per L, exactly the filed table: admitted 1-MiB items 0 (L = 524,288) or 32 (else) — 32 admitted at L = 524,288 is
>   [R], fewer than 32 otherwise [B]; currentSize after 32 = 0 or 33,554,432 (> 0 at L = 524,288 is [R]); failedInserts 32 or 0
>   [B]; the item of `heapSize` = L admitted [B]; the item of L + 8 rejected [R].
> - Positive control [C]: currentSize ≤ 8,388,608 and blockCount ≤ 8.
> - Part 2, every L: currentSize = Σ `heapSize` of the blocks `containsBlock` finds (the weigher, `:95-96`) [B]; the last block
>   cached [B]; dLive ∈ [currentSize − 1 MiB, 1.02 × currentSize + 1 MiB] [B].
> - Part 2, L = 524,288 and 1,048,576: full data blocks cached 0 [R]; currentSize ≤ 524,288 (> 10,000,000 is [R]);
>   failedInserts after the first pass = 18 [B]; dLive ≥ 10,000,000 is [R] (the added B2g row below).
> - Part 2, L = 4,194,304 and unset: full data blocks cached 18 (fewer, with the last block cached, is [R]: "rejected at
>   4 MiB"; nothing cached at all is [B], the harness row); currentSize ∈ [18 × 1,048,577 + h_last, 18 × 1,199,999 + h_last]
>   [B]; failedInserts after the first pass 0 [B].
> - Recorded only (not needed by the claim): hits on the second pass (filed ≈ 1 / 19), failedInserts after the second pass,
>   blockCount, the `[B` delta.
> *Verdict words (both tiers):* any failed [R] → **Refuted — does not cap**; else any failed [V] → **Invalid**; else any
> failed [B] or [C] → **Not confirmed**; else **Confirmed — caps**.
"""

A3ROW = """| (A3) dLive ≥ 10 MB at L below the block heap size while currentSize stays ≤ 524,288 | Counter capped but the real heap grows: the blocks are held elsewhere; claim refuted at the unit level |
"""

A4 = """
> **A4 (stage-4 audit, 2026-12-08) — cluster bands, arithmetic, retained copies and allowances (makes the "≈" values of the
> table above exact; no B3g row changes meaning).** *Arithmetic from source (corrects run E).* A PE cell is
> 4 + 4 + key (2 + 26-byte row + 1 + `info0` + `0` + 8 + 1 = 44) + 100,000 = 100,052 B, plus a memstore-ts vlong (1–9 B), no
> tags; a block closes once ≥ BLOCKSIZE is written (`HFileWriterImpl.java:362-377`). BLOCKSIZE 1 MiB → 11 cells per block,
> N = ceil(10,000 / 11) = **910** data blocks: 909 full blocks of `heapSize` ≈ 1.10 MB (> 1,048,576, so rejected at A and B) and
> one tail block of 1 cell (≈ 0.10 MB, admitted at every knob). BLOCKSIZE 16 MiB → 168 cells per block, N16 = ceil(10,000 / 168)
> = **60**: 59 full blocks of ≈ 16.81 MB (> 16,777,216, rejected at the default) and a tail block of 88 cells (≈ 8.8 MB,
> **admitted**; the filed "≈ 62 blocks" assumed no tail). N and N16 are read from the HFile trailers after the load
> (`dataIndexCount`, single-level index) and the bands use them; 910 and 60 are the expected values (validity).
> *Retained copies counted from source.* Without a combined cache the RegionServer reads a block to be cached into one heap
> buffer, and the cached block wraps that same buffer (A3; `CacheConfig.shouldCacheBlockOnRead`, `:284-295`): one byte array
> per cached block, counted by `heapSize()`. Not counted: `BlockCacheKey` + Caffeine node ≈ 150 B per entry (≈ 0.14 MB at
> N = 910). A rejected block is garbage after its RPC; the scanner is closed before every reading; read-only arms (memstore
> unchanged). hbase:meta / namespace blocks read by each new PE client are cached too (a few 64-KB blocks, present at S0).
> *Allowances:* the filed bands stand and cover JVM drift (≤ 18 MB seen in earlier HBase cases): A/B/E heap < 100 MB against an
> expected ≈ 0.1–8.8 MB; C/D [0.9, 1.2] GB against an expected ≈ 1.00 GB; the histogram is object bytes, not G1 regions
> (a 1.1-MB block is a humongous object in a 2-MB region; region occupancy is recorded only). GB here = 10^9 B. *Bands*
> (`analyze.py cluster`, kinds as A3; ΔF = JMX `blockCacheFailedInsertionCount` difference, size/count = `blockCacheSize` /
> `blockCacheCount`; heap L0/L1 = class-histogram Total at S0/S1, A5):
> - Validity per arm [V]: rs-status shows `TinyLfuBlockCache` and no other cache class; the `Allocating BlockCache` line; the
>   knob in the RegionServer's `/conf` equals the arm's value (absent for unset); JMX heap max 4,294,967,296 and ≥ 5 regions;
>   every PE scan finished 10,000 rows; the table has one HFile, unchanged before and after the arm; L0, L1, L2 present.
>   Load [V]: TLFU and TLFU16 single-level index, 10,000 cells in each of the three tables.
> - Control scan with `cacheBlocks=false` (every arm, A5) [C]: size grows < 20 MB and ΔF = 0.
> - **A, B:** size(S1) < 20 MB [B] (S1 − S0 ≥ 0.5 GB is [R]); count(S1) < 50 [B]; ΔF(S1 − S0) ∈ [N − 1, N + 9] and
>   ΔF(S2 − S0) ∈ [2(N − 1), 2(N − 1) + 20] [B] (the +9/+20 allow a block re-read when the scanner switches from pread to stream,
>   `hbase.storescanner.pread.max.bytes`); L1 − L0 < 100 MB [B] (≥ 0.5 GB is [R]: "JMX cache flat but live heap grows").
> - **C, D:** size(S1) ∈ [0.95, 1.15] GB [B]; count(S1) ∈ [N, N + 50] [B]; ΔF(S1 − S0) = ΔF(S2 − S0) = 0 [B];
>   L1 − L0 ∈ [0.9, 1.2] GB [B].
> - **E:** size(S1) < 20 MB [B] (S1 − S0 ≥ 0.5 GB is [R]); count(S1) < 20 [B]; ΔF(S1 − S0) ∈ [N16 − 1, N16 + 4],
>   ΔF(S2 − S0) ∈ [2(N16 − 1), 2(N16 − 1) + 10] [B]; L1 − L0 < 100 MB [B] (≥ 0.5 GB is [R]).
> - **SB** (B3h control 3, A5) [C]: size(S1) ∈ [0.95, 1.15] GB and ΔF(S1 − S0) = 0.
> - Recorded only (not needed by the claim): the second-scan hit ratio (filed ≈ 0 % / ≥ 95 %), the WARN lines and their text,
>   evictions, L2, G1 region occupancy, the 1-s samples.
"""

A5 = """
> **A5 (stage-4 audit, 2026-12-08) — cluster workload and procedure (replaces B3c's load commands and B3e steps 3–6; the
> knob values, data volume and scans of B3b/B3c are unchanged).**
> - **Load once, three tables** (`cluster-run.sh load`, knob unset): `hbase pe --nomapred --table=<T> --rows=10000
>   --valueSize=100000 --blockSize=<B> --compress=NONE --blockEncoding=NONE
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1` for TLFU (B = 1048576),
>   TLFU16 (B = 16777216, run E) and TLFU64 (B = 65536, B3h control 3; each 100-KB cell is its own block). The split policy keeps
>   one region per table (the default policy splits the first region at 256 MiB, orders 5–6). Each table: `flush`,
>   `major_compact`, wait for `compaction_state` NONE and one HFile; then the trailers (`hbase hfile -m`) are recorded.
> - **Arms**, in order: A (TLFU, 524288), B (TLFU, 1048576), C (TLFU, 4194304), D (TLFU, unset), E (TLFU16, unset),
>   SB (TLFU64, 524288). Every arm is a full restart (ZooKeeper, master, RegionServer) with
>   `hbase.regionserver.compaction.enabled=false`, so the HFiles do not change during the reads. Per arm: wait for ≥ 5 regions;
>   record the RS command line, the `Allocating BlockCache` line, the cache class from `/rs-status` (`curl -sL`, a 302
>   redirect), the knob from `/conf`; reading `start`; a 1-s JMX sampler (recorded); **control scan** `pe --table=<T>
>   --rows=10000 --caching=10 --cacheBlocks=false scan 1` (B3h control 2 in every arm; it also warms the RegionServer and the
>   client path before the baseline, orders 2/7); idle 30 s (JMX values are cached up to 10 s); **S0** and heap **L0**; scan 1
>   (`pe --table=<T> --rows=10000 --caching=10 scan 1`); idle 30 s; **S1** and heap **L1**; scan 2; idle 30 s; **S2** and heap
>   **L2**; WARN lines and ERROR count from the RS log; stop; check no JVM or port is left.
> - **Heap reading** (replaces `GC.heap_info` and `jmap -histo:live | head`): JDK-8 `jcmd <rs pid> GC.run` twice, then
>   `jcmd <rs pid> GC.class_histogram` (live, full GC), its `Total` line kept; at S1 two histograms 5 s apart and the lower
>   Total is L1 (B3h control 5).
> - Run E's table is loaded with the others (not inside E), and B3h control 2 is the per-arm control scan rather than a
>   separate run. Cleanup per B4 at the end; the run folder is trimmed to logs and small readings.
"""

def put_after(anchor, text, before=False):
    global s
    i = s.find(anchor)
    assert i >= 0, anchor
    if before:
        s = s[:i] + text.lstrip('\n') + '\n' + s[i:]
    else:
        j = s.find('\n\n', i)
        s = s[:j + 1] + text + s[j + 1:]

put_after('**B2b. Knobs.**', A1, before=True)
put_after('**B2f. Predictions.**', A2, before=True)
put_after('The claim is wrong if, at `L` = 524,288 or 1,048,576', A3)
i = s.find('| `L`-independent results equal to the default |'); j = s.find('\n', i); s = s[:j + 1] + A3ROW + s[j + 1:]
put_after('Also: for A, B, E the log shows', A4)
put_after('**B3g. Readings.**', A5, before=True)
open(p, 'w').write(s)
print('amended', p)
