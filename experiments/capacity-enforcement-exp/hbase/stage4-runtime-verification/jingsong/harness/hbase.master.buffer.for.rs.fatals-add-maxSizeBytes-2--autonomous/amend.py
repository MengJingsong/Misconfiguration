#!/usr/bin/env python3
"""Writes case-amended.md from case-as-filed.md: the stage-4 audit amendments A1-A6 (2026-12-08, before any reading).
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

A1 = """
> **A1 (stage-4 audit, 2026-12-08, before any reading) — B2a, B2e: build and run on the stage-4 node.** `mvn install` from a
> case copy is not allowed on the shared nodes (it would overwrite `~/.m2`), and `/local` does not exist there. The unit
> tier runs in the per-case copy `pc91:/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1/src`
> made by `copy-source.sh` (rel/2.6.7); the other modules resolve as `2.6.7` from `~/.m2` (node setup build). The test file
> is `harness/TestRsFatalsBound.java`, copied into `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/`. It is
> tagged `LargeTests` instead of `MediumTests` (HBaseJupiterExtension gives a Medium class a 6-min timeout; a Large class
> 13 min; a mini-cluster arm needs more than 6 min with the heap readings). One surefire JVM per test method, one Maven
> invocation each (`harness/unit-run.sh <method>`):
> `mvn -B -pl hbase-server test -Dtest=TestRsFatalsBound#<method> -Dhadoop.profile=3.0 -DfailIfNoTests=false`, Maven
> online, no `-DargLine` (the surefire JVM gets the default `${hbase-surefire.argLine}`: `-Xmx2200m -Xms1000m
> -enableassertions`, Parallel GC; the test logs heap max, GC, assertions and compressed oops). Methods: `direct` (the three
> limits and the edge case in one JVM), `viaMaster1M`, `viaMaster16M`, `viaMaster256M` (one mini cluster per JVM, so no
> earlier master's buffer can be counted in a later arm). The test does not assert: it prints one `O61 SAMPLE` line per
> sample, and the frozen script `harness/analyze_unit.py` applies the bands of A3 (an in-test assert would stop the arm at
> the first miss and lose the later samples). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit
> code. Step 5 (`jps`) becomes the leftovers check of A6.
"""

A2 = """
> **A2 (stage-4 audit, 2026-12-08, before any reading) — B2d: instruments, warm-up and sample order.**
> - **Real heap** is read with the shared measurement library, `experiments/measure-lib/jvm.py live-heap <pid> --classes
>   'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'` (GC.run + GC.run_finalization +
>   `GC.class_histogram` Total), run by the test on its own JVM pid while the test thread waits for it, so the workload is
>   quiescent. It replaces `MemoryMXBean` after `System.gc()`, which counts TLABs/eden (HBase orders 16 and 26: +13 MiB).
>   Resolution: the histogram counts live objects exactly; in the pre-freeze instcheck the same surefire JVM read the same
>   Total ±2 KB between two readings with no work in between. The same histogram gives the **live `LogMessage` instance
>   count**, an exact heap-side reading of the retained message count.
> - **`dumpTo`** is read through a streaming scanner (`TagScanner`, keeps only the current line's first 120 chars): number of
>   messages (lines containing ` reported a fatal error:`), first and last payload tag. The full dump text is never held,
>   so it cannot inflate the heap reading (at 256 MiB it would be ≈ 260 MB of chars).
> - **Sample** (after every wave and at wave 0): `getMessages().size()`, `estimateHeapUsage()`, the dump scan, then the live
>   heap. `heapDelta` = Total − the arm's baseline Total (read just before wave 0). The test also tracks
>   `maxUsageAfterAdd`, the largest `estimateHeapUsage()` read right after any `add` since the baseline.
> - **Warm-up before every baseline** (order 7: a fresh JVM's first baseline carried 8–9 MB that was freed later).
>   `direct`: a discarded arm on a separate 1 MiB buffer (50 reports of the full payload, then dropped) and two heap readings
>   (the first starts the attach listener). `viaMaster`: 64 reports with a 1,024-char payload (tags `#w0#`…`#w63#`)
>   through `reportRSFatalError` into the master's buffer, one dump scan and two heap readings; these warm-up messages stay in
>   the buffer and are in the model (A3).
> - **Edge case** (B2c) after the three `direct` arms: a fresh 1 MiB buffer, 250 reports (tags `#e<i>#`), then one report
>   with a 2 MiB payload; counts and usage before and after.
> - **Wiring:** each arm logs the buffer's `maxSizeBytes` field (reflection). `viaMaster` reads the master's buffer with
>   `getRegionServerFatalLogBuffer()` and sends through `getMasterRpcServices().reportRSFatalError(null, req)` as filed.
> - `viaMaster` heap is **recorded only**: the mini cluster (master, RegionServer, ZooKeeper, HDFS) runs in the same JVM and
>   its background work is not part of the claim; the master's buffer is measured there by count, usage, dump and live
>   instances, and its heap by the cluster tier.
"""

A3 = """
> **A3 (stage-4 audit, 2026-12-08, before any reading) — B2f, B2g: exact model and frozen bands (unit).**
> Predictions come from `harness/model.py`, an exact re-implementation of `add` (`:52-62`) with E = UTF-8 length + 100 and
> the JVM footprint F = align8(16 + length) + 24 (`LogMessage`) + 24 (`LinkedList$Node`) = **65,648 B** per 65,583-byte
> message (compressed oops; 1,136 B per 1,071-byte warm-up message). For `direct` it gives exactly the filed numbers
> (1 MiB: 15 / 985,245 from wave 1; 16 MiB: 250 / 16,420,750 at w = 1, then 255 / 16,749,165; 256 MiB: 250·w, first tags
> `#1985#` / `#1745#` / `#0#`, last `#250w−1#`; edge 15 / 985,245 → 0 / 0). For `viaMaster` the 64 warm-up messages
> (64 × 1,171 = 74,944 B) are in the buffer at wave 0, so the counts differ from `direct` until they are evicted: 1 MiB
> w0 64, then 15; 16 MiB w1 **314** (usage 16,495,694; first `#w0#`), then 255; 256 MiB 64 + 250·w. "viaMaster gives the
> same counts as direct" is replaced by "viaMaster gives the model's counts".
> **Bands** (every one stated with its resolution; `analyze_unit.py`, frozen):
> 1. count, usage, dump count, first and last tag, live `LogMessage` instances = model, exactly, at every wave (exact
>    readings), both methods; warm-up count and usage = model (`viaMaster`).
> 2. usage ≤ limit at every sample and `maxUsageAfterAdd` ≤ limit (w ≥ 1), both methods.
> 3. `direct` heapDelta = model footprint delta (k × 65,648 B) **± 1 MiB** at every wave (w ≥ 1). Allowance: the reading
>    resolution measured before the freeze is ≤ 2 KB; 1 MiB also covers class loading and the `ProcessBuilder`/pipe
>    machinery of the reading itself, and keeps the three arms ≥ 14 MiB apart at their plateaus.
> 4. `viaMaster` the key reaches the buffer: `maxSizeBytes` field = the key.
> 5. edge case = (15, 985,245, 0, 0).
> 6. Positive control (any arm whose limit is above the whole workload's estimate: here 256 MiB): count at w8 ≥ 2,000 and,
>    for `direct`, heapDelta at w8 ≥ 100 MiB (for `viaMaster`, live instances at w8 ≥ 2,000).
> 7. Capped arms (1 and 16 MiB): count at w8 ≤ count at w2 and (`direct`) heapDelta(w8) − heapDelta(w2) ≤ 1 MiB.
> JVM preconditions (else **Not confirmed**): assertions on, compressed oops on (the footprint model assumes them).
> **Rows** (replace B2g's "meaning" column with these verdicts, applied in this order):
> | Readings | Verdict |
> |---|---|
> | a sample, `START`/`END`/`ARM`/`EDGE` line missing, NA or malformed; a JVM precondition fails; the control (band 6) did not grow; `viaMaster` field ≠ key (band 4) | **Not confirmed** (workload/instrument broken, or the key does not reach the buffer) |
> | band 2 or band 7 fails (usage above the limit, count growing after the fill, or `direct` heap growing across waves at 1 or 16 MiB) | **Refuted** (the check does not bound the buffer, or the real heap is not bounded) |
> | every band passes | **Confirmed — caps** |
> | otherwise (e.g. heap per retained message off by more than the allowance, as in the filed "much larger than 65,648 B" row: the cap holds in shape at another scale; the factor is recorded) | **Partial** |
"""

A4 = """
> **A4 (stage-4 audit, 2026-12-08, before any reading) — B3a, B3e: runbook on the stage-4 node.** No build: the node's
> setup build (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, rel/2.6.7, `-Dhadoop.profile=3.0`) is copied to the run folder
> (`$R/hbase`, `$R` = `/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1`); all data under
> `$R` (never `/local`, never `/proj`). `harness/cluster-run.sh <limit> <session>` runs one session:
> - Fresh data dirs per session (`$R/data/<session>/{tmp,root,zk}`), a conf dir per session with the filed
>   `hbase-site.xml` properties and the knob; `HBASE_HEAPSIZE=1g`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` exported (same effect as
>   the filed `hbase-env.sh` lines); `HBASE_OPTS` unset, so the master runs the shipped JDK 8 GC (CMS); default ports
>   2181/16000/16010/16020/16030, checked free first (`jvm.py leftovers`).
> - Standalone mode with `bin/start-hbase.sh` / `bin/stop-hbase.sh` (standalone needs no ssh). Ready = the master log's
>   `Master has completed initialization` (`jvm.py wait-log`, ≤ 240 s), replacing `hbase shell` `status`.
> - Driver `harness/RsFatalLoad.java` as filed, compiled against `bin/hbase --internal-classpath classpath`, plus: an optional
>   tag prefix, an optional `newClientPerCall` flag (warm-up only: each call on its own new `RpcClient`, i.e. its own TCP
>   connection) and one `O61LOAD … ok= fail=` summary line.
> - **Warm-up** (before the baseline): 64 reports with a 1,024-char payload (tags `#w0#`…`#w63#`), each on a new connection,
>   then two live-heap readings. The pre-freeze instcheck showed the master's live heap growing ≈ 245 KB per wave with
>   nothing retained by the buffer: each new client connection started one more of the master's Netty event-loop threads
>   (+10 `FastThreadLocalThread`, their `PoolThreadCache`s and jctools queues between waves 2 and 6), independent of the
>   knob. 64 connections start the event loops (2 × 32 cores) before the baseline.
> - Fixed schedule: wave w = `RsFatalLoad (w−1)·250 w·250 65536` (synchronous calls; the driver exits when the master has
>   handled every report), then the sample at once (replaces "~1 minute between waves").
> - Sessions, in this order: `C1M-a`, `C16M-a`, `C256M-a`, `C1M-b`, `C16M-b`, `C256M-b` (B3e step 6, "repeat each value
>   twice"), then `K0` (key = 0, recorded only, A5). Each ends with `stop-hbase.sh`, a wait on the JVM pid itself
>   (`jvm.py wait-exit`) and `jvm.py leftovers` on the five ports.
"""

A5 = """
> **A5 (stage-4 audit, 2026-12-08, before any reading) — B3d, B3f, B3g: instruments and frozen bands (cluster).**
> - **Live heap and retained count:** `jvm.py live-heap <HMaster pid> --classes '…MemoryBoundedLogMessageBuffer$LogMessage'`
>   after the warm-up (wave 0 = baseline) and after every wave: histogram Total and live `LogMessage` instances. It replaces
>   `jcmd GC.run; jstat -gc` (OU after a GC still holds floating garbage under CMS) and the grep of `[B` (shared with
>   every other byte array). dHeap(w) = Total(w) − Total(0).
> - **`/dump` once per session, after the wave-8 heap reading.** The pre-freeze instcheck found that only the first `/dump`
>   of a master process works: `StateDumpServlet.getRedactedConfiguration` (`:73-87`) writes `******` into the master's
>   *live* `Configuration` for every sensitive key, and `hadoop.security.sensitive-config-keys` matches its own pattern list
>   (Hadoop 3.4.3 `core-default.xml`), so every later `/dump` throws `PatternSyntaxException: Dangling meta character '*'`
>   in `ConfigRedactor.<init>` and prints nothing of the buffer. The per-wave count therefore comes from the live
>   instances; `/dump` gives the count and first/last tags at wave 8 (the plateau). Parsed from the
>   `Recent regionserver aborts:` section up to the `Logs` line.
> - **Model** (`harness/model.py`, as A3) with the 64 warm-up messages in the buffer: 1 MiB 64 at w0, then 15;
>   16 MiB 314 at w1, then 255; 256 MiB 64 + 250·w. Footprint delta vs w0: 1 MiB 984,720 − 72,704 = 912,016 B;
>   16 MiB 16,412,000 at w1, then 16,667,536 B; 256 MiB 16,412,000·w B.
> - **Bands** (`analyze_cluster.py`, frozen), per session:
>   1. live `LogMessage` instances = model, exactly, at every wave (exact reading);
>   2. dHeap(w) = model footprint delta **± 2 MiB** (w ≥ 1). Allowance: without the 64-connection warm-up the master
>      grew ≈ 245 KB per wave from new event-loop threads (instcheck IC2-4M); with it the pre-freeze sessions PF-4M and
>      PF-64M read dHeap − model = +12.6 KB, +25 KB, … (≤ 2 driver connections per wave, CMS/histogram noise; idle readings
>      5 s apart agreed within 20 KB). 2 MiB is ≈ 20 × the residual drift over 8 waves, covers one missed event-loop start per
>      connection of the session (≈ 18 × 120 KB), and keeps the 1 MiB and 16 MiB plateaus ≥ 11 MiB apart;
>   3. capped sessions (1 and 16 MiB): instances(w8) ≤ instances(w2) and dHeap(w8) − dHeap(w2) ≤ 2 MiB;
>   4. control session (limit above the workload, 256 MiB): instances(w8) ≥ 2,000 and dHeap(w8) ≥ 100 MiB;
>   5. `/dump` at w8: count, first and last tag = model;
>   6. validity: every driver line `ok` = calls sent, `fail` = 0.
> - **Recorded only** (not needed by B1): log-directory growth, `/dump` bytes, the plateau factor dHeap/model, the B3f
>   "difference in live `byte[]` between 1 MiB and 256 MiB" (it follows from bands 2 and 4), and the key = 0 session
>   (`K0`: whether the master exits with `IllegalArgumentException`).
> - **Rows** (applied in this order): a session, sample, `/dump` or driver line missing/NA/malformed, a driver failure, or the
>   control not growing → **Not confirmed**; band 3 fails (count or heap rising after the fill at 1 or 16 MiB) →
>   **Refuted**; every band passes → **Confirmed — caps**; otherwise (e.g. a plateau far from k × 65,648 B; the factor is
>   recorded) → **Partial**. B3g's rows map onto these: "counts flat at 15 / 255, heap flat, 256 MiB grows" = Confirmed;
>   "counts rise" and "counts flat but heap rises" = Refuted; "plateau ≫ k × 65,648" = Partial; "control flat / count 0" =
>   Not confirmed; "master does not start with 0" = recorded only.
"""

A6 = """
> **A6 (stage-4 audit, 2026-12-08, before any reading) — B4: paths and cleanup.** Everything runs under the run folder `$R`
> on `pc91` (source copy, distribution copy, data, logs, driver). After the run: no java process of this user, nothing on
> the five ports (`jvm.py leftovers`), and the run folder trimmed (source copy, distribution copy, data dirs, `target/`
> deleted; logs, conf, harness and readings kept; surefire output gzipped).
"""


def ins_before(text, marker, block):
    i = text.index(marker)
    return text[:i] + block.lstrip('\n') + '\n' + text[i:]


def main(src, dst):
    t = open(src).read()
    t = ins_before(t, '**B2b. Knobs.**', A1)
    t = ins_before(t, '**B2e. Procedure.**', A2)
    t = ins_before(t, '**B2h. Controls.**', A3)
    t = ins_before(t, '**B3b. Knobs.**', A4)
    t = ins_before(t, '**B3h. Controls.**', A5)
    t = ins_before(t, '## C. Sources read', A6)
    open(dst, 'w').write(t)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
