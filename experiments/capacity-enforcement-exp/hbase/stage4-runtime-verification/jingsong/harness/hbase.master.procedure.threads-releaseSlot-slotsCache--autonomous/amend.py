#!/usr/bin/env python3
"""Inserts the stage-4 audit amendments A1-A10 (2026-12-08) into case-amended.md, next to the text they change."""
import sys
p = sys.argv[1]
s = open(p).read()
def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)
H = "\n\n> **Stage-4 amendment {n} (2026-12-08, audit, before the freeze; no reading existed).** "

after("**B2a. Environment and build.**", H.format(n="A1") + """*Runbook defect, B2a and B2e steps 1, 3, 4, 6.*
> (1) `mvn … install` from a case copy is not allowed on the shared nodes (it would overwrite the shared `~/.m2`):
> the source copy is made with the environment's `copy-source.sh pc75:<run folder>/src` (rel/2.6.7 plus a git baseline),
> and the test runs from that copy with Maven online: `mvn -B -pl hbase-procedure test -Dtest=TestSlotsCacheBound
> -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -Dtest.output.tofile=false -DfailIfNoTests=false` (dependencies `2.6.7` from
> the node's `~/.m2`). All paths `/mydata/s4-slots/…` become the run folder
> `/mydata/jingsong-s4-hbase/hbase.master.procedure.threads-releaseSlot-slotsCache-run1/`.
> (2) **The test source below does not compile**: `runOne` assigns `store = null` after a lambda captured `store`
> (`javac`: "local variables referenced from a lambda expression must be final or effectively final", lines 82–83 of the
> filed class; checked 2026-12-08 on the node, `run1/filed-test-compile-check.txt`). The test that runs is
> `harness/TestSlotsCacheBound.java` (same package, same `newStore`, same knobs, workload and observables as below, with
> the changes of A2–A4); the code block below is kept as filed for the record.
> (3) JVM: surefire's `hbase-surefire.argLine` (`-enableassertions -Xmx3g -Xms1000m`, no GC flag → Parallel GC on
> JDK 8); the test prints its JVM arguments and collectors on an `ENV` line.""")

after("**B2c. Workload.**", H.format(n="A2") + """*Gated arm (B2c, B2g row 4).* The premise "all M threads hold a slot at once"
> depends on thread scheduling: a writer of the first sync batch can release its slot before a late writer has acquired
> one, so the peak number of holders (and with it `cacheSize`) is not fixed by the source. The file's own remedy (B2g
> row 4: "add a barrier inside the writer") is applied as a **gated arm**: in each round the test thread takes the
> store's private `ReentrantLock lock` (by reflection) before releasing the latch and holds it until every one of the M
> writers is queued on it inside `pushData` (`lock.hasQueuedThread(t)` for each writer, timeout 120 s), i.e. each
> writer has acquired a slot (`acquireSlot`, `:694-697`) and serialized its procedure into it (`:530-543`). The store's
> code is not changed; the gate only delays the first sync, as a slow WAL sync would. The **natural arm** (latch only,
> exactly as filed) is kept and run after the gated arm on the same grid. Rounds R = 3 in both arms.""")

after("- **Not directly observable:**", "")
after("""  - the exact growth of b(S), which depends on protobuf's write chunking. The ratio `retained/(cacheSize·S)` gives it.""",
H.format(n="A3") + """*Instruments and retained-copy accounting (B2d).*
> (1) **Every retained copy on the measured path:** (a) one `byte[]` per `ByteSlot` that ever held an insert entry,
> kept by `reset()` when ≤ 64 MiB (`ByteSlot.java:52-58`); (b) a slot used only by deletes keeps a 128-byte buffer
> (delete entry 7 B, aligned to `GROW_ALIGN` = 128, `ByteSlot.java:104-106`), so `retained` is never 0 once a slot has
> served a delete; (c) `slots[]` (`WALProcedureStore.java:280, :740`) keeps references to the last batch's slots, the
> same objects as in the cache: no extra bytes; (d) the procedure's payload, its `ByteString` copy and the `Any` value
> are transient (released when the writer returns); (e) store overhead outside the cache (tracker nodes, sync-metrics
> queue, `ProcedureWALFile` list, the closed stream's buffers) is < 1 MiB. **b(S):** `writeDelimitedTo` with a 4096-byte
> `CodedOutputStream` hands the slot one 4096-byte write, the rest of the state bytes as one direct write, and the
> 3-byte `executed` field at flush; `ensureCapacity` then gives b = align128(T − 3) unless the last 3 bytes cross a
> 128-byte boundary (then doubling). For S = 1 MiB, T = 1,048,732 B and b = **1,048,832 B** expected (60 MiB: 62,914,816;
> 80 MiB: 83,886,336 > 64 MiB, dropped) — computed by `harness/bsize.py` from the source, used as INFO; the frozen band
> is S ≤ b ≤ b_max = 2·(S + 8 KiB) (covers a doubling). Proc ids start at 2^20 so every insert entry has the same
> size (3-byte varint) and a reused slot never regrows.
> (2) **Sync batches:** `getSyncMetrics()` keeps only the last `hbase.procedure.store.wal.sync.stats.count` batches
> (default 10, `WALProcedureStore.java:157-159, :301-302`), so `max(syncedEntries)` would miss early batches; the
> test sets it to 1,000,000 (instrument only) and also records the number of batches, the batches above `numSlots`
> and the sum of `syncedEntries`, which must equal 2·M·R (every insert and delete synced once).
> (3) **Heap:** each reading is `System.runFinalization()` + `System.gc()` three times (200 ms apart), one more
> `System.gc()`, then `MemoryMXBean` used heap read at once. The store lives only inside a helper method; `heapGone` is
> read after that frame has returned. A **discarded warm-up arm** (gated and natural, N = 4, M = 16, R = 1) runs first
> in the same JVM; every reading is taken after it (lessons of orders 3, 7, 14). **Allowance** for every heap band:
> 10 % of `retained` + 8 MiB — the eden reading is TLAB-granular (up to a few MiB per allocating thread after a GC,
> lesson of order 16), plus < 1 MiB store overhead (1e) and JVM noise.
> (4) Additional per-run readings: `nullSlots`, `bigSlots` (buffers > 4 KiB), `maxBuf`, a histogram of buffer
> lengths, `cacheSizeAfterStop`, writer errors; gated arm: `gateQueuedMin` (fewest writers queued at the gate over the
> rounds) and `cacheAtGate` (cache size while the gate holds, per round). Lines are tagged `SLOTREADING` (stdout and
> `hbase-procedure/target/slot-readings.txt`) and checked by `harness/check-unit.py`, which applies exactly the bands of
> A4 (known-answer tested on synthetic input before the first reading).""")

after("**B2f. Predictions** (S = 1 MiB, b = b(1 MiB) ∈ [1 MiB, 2 MiB]).", H.format(n="A4") + """*Predictions as frozen (replace the list below where they differ).*
> b_max = 2·(1 MiB + 8 KiB); allowance A(r) = 0.10·r + 8 MiB; R = 3.
> **Gated arm**, every (N = numSlots, M) of the grid:
> - **G0** no writer error; Σ syncedEntries = 2·M·R.
> - **G1** after start: `cacheSize = N`, `retained = 0`.
> - **G2** at the gate: `gateQueuedMin = M`; `cacheAtGate` in round 1 = max(0, N − M).
> - **G3** after the workload: `cacheSize = max(N, M)` exactly, and unchanged after `stop()`.
> - **G4** `retained` ∈ [M·S, M·b_max + N·4 KiB] when M > N, and ∈ [M·S, min(N, 3M)·b_max + N·4 KiB] when M ≤ N;
>   `bigSlots ≥ M`. (Expected exactly M·1,048,832 + small buffers when M > N — INFO.)
> - **G5** flat in N: at M = 128, `cacheSize = 128` and `retained` equal within b_max for N = 4, 16, 64.
> - **G6** heap: |`heapDelta` − `retained`| ≤ A(retained) and |`heapWith` − `heapStopped`| ≤ A(retained).
> - **G7** positive control (batch): `maxSyncBatch = min(M, N)` and no batch above N.
> **Natural arm** (as filed, scheduling-dependent), every (N, M):
> - **N0/N1** as G0/G1. **N2** N ≤ `cacheSize` ≤ max(N, M) (the upper bound is exact: one slot per writer at a time).
> - **N3** for M ≥ 2N: `cacheSize > N` (the pool grows past `numSlots` without the gate).
> - **N4** every batch ≤ N. The filed bands `cacheSize ≥ max(N, 0.9·M)`, `retained ≥ M·S` and the heap relation are
>   reported for the natural arm as INFO only (they depend on scheduling, A2).
> **Reset control** (N = 4, M = 1, R = 1, natural): **R1** `reset60`: `cacheSize = 4`, `retained` ∈ [60 MiB, 61 MiB + 4 KiB]
> (the 60 MiB slot + one 128 B delete slot), `nullSlots = 2`, heap as G6; **R2** `reset80`: `cacheSize = 4`,
> `retained` ≤ 4 KiB (the filed "retained = 0" misses the delete slot's 128 B buffer, A3(1b)), `nullSlots = 3`,
> |`heapDelta` − `retained`| ≤ A(retained); both Σ syncedEntries = 2.""")

after("**B2g. Readings.**", H.format(n="A5") + """*Verdict names (README "Verdict wording"; claim B1 = "does not cap").*
> - **Confirmed — does not cap:** G0–G7 hold for every gated run, R1 and R2 hold, and N0–N4 hold (rows 1 of the table).
> - **Refuted — caps:** a gated run with M > N has `cacheSize ≤ N` or `retained ≤ N·b_max`, or at M = 128 `retained`
>   scales with N (rows 2–3).
> - **Partial:** the claim's readings hold (G3, G4, G5 for M > N) but another frozen band misses; Partial does not
>   settle the tier (tier rule 2026-12-07).
> - **Not confirmed:** the gate is not reached (`gateQueuedMin < M`) or a positive control fails (G7, R1, R2) (rows 4, 6, 7).
> - **Invalid:** the test does not run, a writer errors, or Σ syncedEntries ≠ 2·M·R (instrument).""")

after("**B2e. Procedure.**", H.format(n="A6") + """*Procedure as run.* `harness/unit-run.sh compile` (instrument check: `test-compile`
> of the copy with the harness class), then `harness/unit-run.sh run` on the node (log `unit-run.log`, readings
> `unit/slot-readings.txt`, surefire report), then `harness/check-unit.py unit/slot-readings.txt`. One test method runs,
> in this order: warm-up (discarded), gated grid (N ∈ {4, 16, 64} × M ∈ {1, 4, 16, 64, 128}), natural grid (same),
> `reset60`, `reset80`. Steps 1–6 below apply with A1's commands.""")

after("**B3a. Environment and build.**", H.format(n="A7") + """*Runbook defect (B3a, B3e steps 1 and 4).* No build from the case copy: the node's
> built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7, Hadoop 3.4.3 jars) is copied to
> `<run folder>/hbase` (environment.md §4). Paths `/mydata/s4-slots/{root,tmp,zk,logs,pids}` become
> `<run folder>/{root,tmp,zk,cluster/<run>/logs,pids}`; the shipped `hbase-site.xml` gets `hbase.tmp.dir`,
> `hbase.rootdir=file://<run folder>/root`, `hbase.zookeeper.property.dataDir` and the knob. `hbase-env.sh` stays as
> shipped; `HBASE_HEAPSIZE=1G`, `HBASE_MASTER_OPTS=-verbose:class`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` and `HBASE_CONF_DIR`
> are exported by the run script instead (same effect: `bin/hbase` reads them from the environment). GC is the shipped
> JDK 8 default (CMS). `jcmd`/`jstat` are the JDK 8 ones. Ports 2181/16000/16010/16020/16030 are checked free first.""")

after("**B3e. Procedure.**", H.format(n="A8") + """*Procedure as run* (`harness/cluster-run.sh`, log `cluster/cluster-run.log`).
> Run A (knob 4, no `MasterProcWALs`) then run B (knob 64, after `mkdir <rootdir>/MasterProcWALs`, restart on the same
> root). Per run: `start-hbase.sh`; wait for "Master has completed initialization"; a histogram 5 s later (`startup`),
> then every 30 s during the workload (`workload`) and one after it (`final`); each histogram is the full
> `jcmd <pid> GC.class_histogram` (it forces a full GC), summarised to the instance counts of `ByteSlot`,
> `WALProcedureStore`, `RegionProcedureStore` and the `Total` line; `jstat -gcutil` once per sample (context only, in
> place of the 5 s stream). Workload: `hbase pe --nomapred --rows=10000 randomWrite 4` in the background and, at the same
> time, `hbase shell -n ddl.rb` with 600 explicit lines (`create 't<i>','f'`, `disable`, `drop`, i = 0…199) and `exit`.
> Class loading is counted with the exact pattern `[Loaded org.apache.hadoop.hbase.procedure2.util.ByteSlot ` (and
> `…store.wal.WALProcedureStore `, trailing space, so the nested `WALProcedureStore$LeaseRecovery` interface, which
> every master loads through `MasterProcedureEnv.FsUtilsLeaseRecovery`, is not counted). Stop with `stop-hbase.sh`,
> waiting for the JVM pid itself. Checked by `harness/check-cluster.py` (known-answer tested before the first reading).""")

after("**B3f. Predictions.**", H.format(n="A9") + """*Predictions as frozen.*
> - **C·1** (both runs) the knob reaches the master: "Starting the Region Procedure Store, number threads=K" and
>   "Starting K core workers" with K = 4 (A) and 64 (B).
> - **C·2** `[Loaded` lines: run A 0 for `ByteSlot` and 0 for `WALProcedureStore`; run B exactly 1 each.
> - **C·3** run A: no migration line; run B: "The old WALProcedureStore wal directory … exists, migrating…",
>   "Migrated 0 existing procedures from the old storage format." and "Migration of WALProcedureStore finished".
> - **C·4** every histogram (startup, ≥ 1 during the workload, final) of both runs: `ByteSlot` 0, `WALProcedureStore` 0,
>   `RegionProcedureStore` 1. (The migration's pool is unreachable once `tryMigrate` returns, and each histogram forces
>   a full GC, so the filed "at most 64 empty slots before the first GC" cannot appear.)
> - **C·5** the workload completes: DDL shell exit 0 with 200 "Created table t…" lines; PE exit 0.
> - **CB6** run B: `<rootdir>/MasterProcWALs` is absent after initialization.""")

after("**B3g. Readings.**", H.format(n="A10") + """*Verdict names.*
> - **Confirmed — does not cap** (row 1): C·1–C·5 and CB6 hold. What it establishes: in a 2.6.7 daemon the slot pool is
>   never on a write path, so `hbase.master.procedure.threads` governs no `ByteSlot` memory there, under real procedure
>   load and with the knob at 4 and 64; the migration run is this tier's positive control (the instruments do see the
>   WAL store when the daemon starts it, and the knob reaches the master). The README rule "limit never reached → never
>   Confirmed" is read here as not applying: this tier's claim is that the path is unreachable, which a reached limit
>   would refute (row 2). Recorded as an owner call; reading the tier as `n/a` instead gives the same outcome class.
> - **Refuted — caps / on a live path** (row 2): any histogram with `ByteSlot` or `WALProcedureStore` > 0.
> - **Partial:** `ByteSlot` loaded in run A but no instance in any histogram (the class-loading prediction misses, the
>   pool is still absent).
> - **Not confirmed:** run B shows no migration lines or no `[Loaded ByteSlot` (row 3: the control did not fire), the
>   knob lines are missing, or the workload does not complete.
> - **Invalid:** `RegionProcedureStore` absent from a histogram (row 4: wrong JVM).""")

open(p, "w").write(s)
print("ok")
