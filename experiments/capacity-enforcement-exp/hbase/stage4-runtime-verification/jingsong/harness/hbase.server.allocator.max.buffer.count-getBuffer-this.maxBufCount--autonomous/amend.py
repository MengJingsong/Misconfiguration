#!/usr/bin/env python3
"""Writes the audit amendments A1-A7 (2026-12-08, stage 4, order 20) into case-amended.md, next to the text they change."""
import sys
p = sys.argv[1]
s = open(p).read()
R = '/mydata/jingsong-s4-hbase/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount-run1'

def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)

A1 = f'''

> **A1 (2026-12-08, stage 4 audit, runbook only).** Node `pc99`, run folder `$R` = `{R}` (local disk). Source: a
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
> before the freeze).'''

A2 = '''

> **A2 (2026-12-08, stage 4 audit, runbook only).** One looping `@Test` (`testMaxBufferCountCap`) runs, in this order: a
> **discarded warm-up arm** (cap 2, phases 1–3), U0, U1, U2, U3, U4, U5, U6 (phases 1–3 each), the concurrency phase with
> the U2 setting (`CU2`, cap 10) and with the U3 setting (`CU3`, cap 100), and the positive-direction control of B2h (`PC`:
> cap 1000, K = 200, phase 1 only). Before every `D0` reading: `System.gc()`, `System.runFinalization()`, `System.gc()`.
> Each case releases everything and calls `alloc.clean()` in `finally`. The test prints one `ROW <case> phase=<p> …` line
> per phase (used, total, poolBytes, heapBytes, `dD` = direct `MemoryUsed − D0`, `dCount` = direct `Count − C0`, held
> direct/heap buffer counts, phase-2 buffer shapes) and asserts nothing about the predictions; `analyze.py unit` applies the
> bands of A4 to the printed lines. The surefire report must show `Tests run: 1, Failures: 0, Errors: 0` (an exception
> fails it). U4 and U5 use `new Configuration(false)`; U0–U3 and the concurrency/PC allocators use `new Configuration(false)`
> with the key set; U6 uses `HBaseConfiguration.create()` plus the alias, as filed.'''

A3 = '''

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
>   (Jetty buffers, transient JDK buffers, ZooKeeper client, between-run differences in B).'''

A4 = '''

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
>   alone; repeated → **Refuted**, not repeated → **Not confirmed**. Row 4 or any other claim band missed → **Not confirmed**.'''

A5 = '''

> **A5 (2026-12-08, stage 4 audit; environment of B3a as run).** `$RUN` = `$R/cluster` (A1). `hbase-site.xml` as filed, with
> `file://$R/cluster/data/{hbase,wal}`, `hbase.tmp.dir` and the ZooKeeper data dir under `$R/cluster/data`, plus the
> per-run key (B3b). `hbase-env.sh`: `HBASE_MANAGES_ZK=true`, `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=1g` (applies to every
> `bin/hbase` JVM, including the PE clients and the shell), and `HBASE_REGIONSERVER_OPTS` = `-Djdk.nio.maxCachedBufferSize=0
> -Dcom.sun.management.jmxremote=false -XX:NativeMemoryTracking=summary -Xloggc:<run log dir>/gc-rs.log -XX:+PrintGCDetails
> -XX:+PrintGCDateStamps` (A3: 0 instead of 262144; NMT and the GC log are recorded instruments). GC is the `bin/hbase`
> JDK 8 default (CMS). `HBASE_LOG_DIR` is per run (`$R/cluster/out/<run>/`), `HBASE_PID_DIR=$R/cluster/pids`. Default
> ports (2181, 16000, 16010, 16020, 16030), checked free before every start.'''

A6 = '''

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
>    the metrics system; the final reading is 30 s after the scans.'''

A7 = '''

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
>   (rows 5–7), or any other claim band missed → **Not confirmed**.'''

after("- JVM options: the pom's surefire `argLine` (`pom.xml:739-743`, `-Xmx2200m`). On JDK 8 the default `MaxDirectMemorySize` equals `-Xmx` (≈2.2 GB), well above the largest pool in the test (123.8 MB).", A1)
after("Arithmetic: phase 1 asks for N + 50 > N buffers, so the check at `:386` must return true for at least 50 calls.", A3.split('\n>\n> Cluster tier')[0] if False else A3)
after("3. Keep the report file with the printed values.", A2)
after("- Concurrency (U2, U3): final `getUsedBufferCount()` ≤ N (expected = N) and ΔD ≤ N×66560 + 1 MiB.", A4)
after("  - Write the real path in place of `$RUN`.", A5)
after("4. At the end, run `stop-hbase.sh` and check with `jps` that no HMaster/HRegionServer/HQuorumPeer/PerformanceEvaluation process remains.", A6)
after("In every run, UsedBufferCount ≤ TotalBufferCount at every sample, and (MemoryUsed − B) ≤ TotalBufferCount × 66560 + 16 MiB. Across C1→C2→C4, MemoryUsed − B rises with the cap until the cap exceeds D, then flattens at D×66560.", A7)
# header note
after("| Ground | — |", "\n| Stage-4 amendments | A1–A7, 2026-12-08 (stage-4 audit, order 20, node `pc99`), each next to the text it changes. |")
open(p, 'w').write(s)
print('ok')
