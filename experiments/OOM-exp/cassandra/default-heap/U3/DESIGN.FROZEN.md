# U3 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-18 01:11–01:48 EST by a fresh worker (did not design, run or analyse U3's stage 2). Node `pc75`
(`node3.jason92-326665`, 2 × Xeon E5-2660 v2, 40 logical CPUs, 125 GiB RAM, 8 GiB swap, `/mydata` 691 G free), lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 U3 (A11 default-heap batch B; node pc75; 2026-12-18T01:11:21-05:00)` (checked
at start; `lib.sh preflight` and `seq.sh` refuse to start unless it names U3). Run data `pc75:/mydata/jingsong-oom/a11-U3/`.
Final place of this file: `experiments/OOM-exp/cassandra/default-heap/U3/`.*

Case file: [`../../cases/items_per_collection--whole-collection-read-materialization/items_per_collection--whole-collection-read-materialization.md`](../../cases/items_per_collection--whole-collection-read-materialization/items_per_collection--whole-collection-read-materialization.md)
(below `CF`; §2 frozen design, §3 runs with amendments A1–A4 and D1–D7, §4 verdict); stage 3-b
[`../../stage3b-client-trigger/U3.md`](../../stage3b-client-trigger/U3.md) (data role, alone; not needed for this arm);
the coordinator's paper check of 2026-12-17 (`~/a11-batchB/paper-check/U3.md`, below `PC`; an input, checked below). Shape
follows the siblings [`../U17/DESIGN.md`](../U17/DESIGN.md), [`../B13/DESIGN.md`](../B13/DESIGN.md) and
[`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does U3's **verified test arm T** (16 client processes, one connection each, each in a closed loop of the prepared
`SELECT v FROM u3.<t> WHERE k = ?` over 8 partitions of a `set<int>` grown by appends, retry at once on any error; every
read deserializes the whole stored set into one row on the replica, ≈ 140–150 B of heap per item) reach its endpoint —
**`java.lang.OutOfMemoryError: Java heap space`** — when the budget is Cassandra's shipped default on a 125 GiB node
(`MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset: `conf/cassandra-env.sh` resolves G1's
min(½ RAM, 31,744 MiB) heap and 15,872 MiB direct) and the client-chosen data shape is scaled to that heap?

**The reading so far, traced to its arm.** No valid run at 31,744 MiB exists. `CF:358` (HS16G, heap-search arm S8 with
`MAX_HEAP_SIZE` unset, `s8m`) was cgroup-killed 2 s into JVM start by stage 2's 30G guard (`-XX:+AlwaysPreTouch` of a
31 GiB heap; amendment A4, `CF:447-452`): no client ran, not a reading. The nearest valid readings are the same S8 arm at
`MAX_HEAP_SIZE=15872M` set explicitly (HS16Gx, r2, r3; `CF:361-363`): M = 8·10⁶, c = 16, **no OOM in the 180 s window
0/3, GC service loss 3/3** (heap 15.83 of 15.87 GB, ≥ 90 % STW from ≈ 60 s to the stop at ≈ 290–315 s). Those are runs of
the test arm's load scaled by stage 2's own rule (§3), not a diagnostic arm, but at half the shipped heap and with a
fixed 180 s window, which the case itself says set the boundary there (`CF:375-377`, `:515-516`). V1 at the verified
budget is T1–T3 at 2 GiB (`CF:335-337`, 3/3 at 10.4–13.5 s); the largest failing budget is 8 GiB (HS8G ×3, `CF:357-360`).

## 2. What is identical to stage 2's T (and its heap-search steps)

| Item | Stage 2 (`pc99`, 2026-11-17/18) | Here (D-T, D-C, `pc75`) |
|---|---|---|
| Build | `pc99:/mydata/s4/cassandra-base` → `/mydata/s4/u3-w1/cassandra`, `5.0.9-SNAPSHOT`, OpenJDK 11.0.33 (`CF:317`) | `pc75:/mydata/s4/cassandra-base` (`bin conf lib build pylib tools`) copied to `a11-U3/cassandra`, never modified; jar sha256 `570b5249d9b9…bea90176e` (pc75's build of the same pinned 5.0.9 source; U17's/U7's jar), `conf/` identical to the base (`diff -r`); OpenJDK 11.0.33 (full JDK: `jcmd` attaches, measure-lib works) |
| JVM / GC | shipped `jvm11-server.options` (G1 `:63`, 16 MiB regions `:66`, `MaxGCPauseMillis=300` `:79`), `jvm-server.options` (`+HeapDumpOnOutOfMemoryError` `:120`, `+AlwaysPreTouch` `:128`), `cassandra-env.sh` (`OnOutOfMemoryError=kill -9 %p`, heap dump path) | identical files and options; **dump on OOM kept** (shipped; stage 2 kept it at every heap). `ParallelGCThreads`/`ConcGCThreads` = the CPU count that `cassandra-env.sh` reads from `/proc/cpuinfo`: pc99 32, **pc75 40** (instcheck `VM.flags`). Not pinned: a `taskset` to 32 CPUs would leave 40 GC threads on 32 CPUs (the shipped script ignores affinity), which is neither node's default |
| Topology | single node 127.0.0.1 (coordinator = replica), clients on the same node | identical |
| conf diff | the five directory keys only (`yaml-diff.txt` per run) | identical (`write_yaml` unchanged) |
| Capacity settings (V6) | every protection-map row at default (`CF:114-123`): collection guardrails off (`Config.java:918,920`), read thresholds off, `concurrent_reads` 32 (`:179`), `native_transport_max_threads` 128 (`:283`), `read_request_timeout` 5,000 ms (`:145`), `native_transport_timeout` 12 s, in-flight request limits heap/10 and heap/40 | same file; heap-derived ones move by themselves: in-flight heap/10 = 3,174 MiB, per IP heap/40 = 794 MiB (charge ≈ 100 B per `SELECT`, irrelevant); `memtable_heap_space` ¼ heap = 7,936 MiB (no writes during a run) |
| Container | `systemd-run --user --scope -p MemoryMax=<guard> -p MemorySwapMax=0`; guard only, a cgroup kill makes the run invalid | identical rule, guard **80G** (≥ heap 31 GiB + direct 15.5 GiB + a 31 GiB dump's page cache); `oom_kill` read every 1 s |
| Data procedure | appends `UPDATE u3.<t> SET v = v + ? WHERE k = ?` of chunk = 100,000 distinct ints `range(j·chunk, (j+1)·chunk)`, P = 8 partitions; rows as `UNLOGGED BATCH`es of 1,000, 32 in flight; flush, `compact` per table → 1 SSTable; drain; golden copy per run (`CF:180-186`) | identical statements; the 8 partitions are loaded by 8 processes in parallel (`loadsetp`/`loadrowsp`, one process per k running exactly stage 2's statements for that k); load heap 24G (a load lifetime, not a reading); tables of other sizes not loaded |
| Client | `u3client.py readers <table> <mode> 16 <window>`: 16 forked processes, own `Cluster` each, protocol v5, CL ONE, `request_timeout` 60 s, k = (i + n) mod 8, retry at once on error, exit on connection loss; `set` mode patches `SetType.deserialize_safe` to count; `rows` mode `fetch_size` 5,000, all pages | `readers` code byte-identical (the file adds only load/check commands, §7) |
| Run procedure | clean start from golden data, wait `UN` + binary running, settle 10 s, clients, window from the first client, stop clients, survivors `GC.class_histogram`, `stopdaemon` (kill after 90 s), D7 dump wait (`CF:188-192`, `:443-446`) | identical (`run.sh` = stage 2's `run-r.sh` with the changes in its header); dump wait ≤ 1,800 s (31 GiB dump) |
| Instruments | O1 unrotated `gc-pauses.log` + shipped `gc.log`; O2 `node.out`/`system.log` (StatusLogger); O3 dump at OOM parsed by `hprof_histo.py`; O4 histogram at the window end; O5 cgroup memory 1 s; O6 `tpstats` 5 s; O7 client lines (`CF:208-219`) | identical, `analyze.py`, `a2.py`, `hprof_histo.py` byte-identical; additions in §5 |
| Endpoint | heap OOM = `OutOfMemoryError` with `oom_kill` 0; first OOME = hprof creation (D5); A1 workload validity (every client issued ≥ 1 read); A2 OOME inside the window counts even if the shipped kill comes later; cgroup kill or other death invalid; service loss ≥ 90 % STW over ≥ 60 s recorded, not OOM (`CF:253-256`, `:409-421`) | identical, coded in `verdict.py` (§6), plus the owner's VM-limit ruling of 2026-12-10 |

## 3. The changes: budget, data shape, load scaled to the budget

- **Budget (the change).** `run.sh … unset …` starts `bin/cassandra` under `env -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE
  -u MAX_HEAP_SIZE` (`run.meta`) and passes no `-Xmx/-Xmn/-XX:MaxDirectMemorySize`. `verdict.py` marks a run INVALID
  unless the running JVM's `jcmd VM.flags` show `MaxHeapSize=33285996544` (31,744 MiB) and `MaxDirectMemorySize=16642998272`
  (15,872 MiB). Pre-freeze instchecks: both present, `+UseG1GC`, `ParallelGCThreads=40`, `-Xms31744M -Xmx31744M` in the JVM
  arguments, RssAnon 34.75 GB pre-touched at ready (`run/IC-set/`, `run/IC-rows/`). Memory on pc75: `free -g` 125 total,
  123 available at start; victim ≈ 32.5 GiB RSS + direct in use (≤ 16 × 124 MB encoded responses ≈ 2 GB if any read
  finishes) + 16 clients (≈ 0.2 GB each, + one 124 MB response if any finishes) ≈ 40 GiB < 125 GiB; one Cassandra at a time.
- **Data shape (owner ruling 2026-12-18, A11 batch B item 4).** At the verified shape (M = 10⁶ items per set) the case is
  **bounded below the shipped heap by its own bound — "no OOM by own bound"**: a row costs ≈ 150 B × 10⁶ = 150 MB
  (`CF:51-53`, `:157`); the replica can build at most `concurrent_reads` = 32 rows at once (inline reads take a permit
  too) and the coordinator at most `native_transport_max_threads` = 128 copies, so the held total is ≤ 32 × 150 MB =
  4.8 GB on the replica and ≤ (32 + 128) × 150 MB = 24.0 GB = 22,900 MiB with a coordinator copy on every NTR thread,
  below 31,744 MiB (= 33.29 GB) even then. (PC §3 has 25.6 GB with 160 MB per row; same conclusion.) The owner allows
  the client-chosen data shape to change within shipped limits. **The one shape change: M, the items per stored set,
  10⁶ → 15,500,000.** Everything else of the shape is unchanged: `set<int>` (4-byte ints), P = 8 partitions, appends of
  100,000 distinct ints (155 per partition, 1,240 in all; each ≈ 0.5 MB < `max_mutation_size` 16 MiB =
  `commitlog_segment_size` 32 MiB / 2, `DatabaseDescriptor.java:898-899`), within the documented 2·10⁹-item limit
  (`CF:59-64`), guardrails off.

### 3.1 Load and cap scaling rule (written before the first counted run)

What in stage 2's design scales with the heap H, from the source and the stage-2 readings:

1. **Items per set M (the load).** The holder is one whole-collection row per read being built, b × M bytes, b ≈ 141 B
   per item at the OOM (dumps: 15.20–15.22 M `ArrayCell` filling 2 GiB, 61.74 M filling 8 GiB, `CF:334-337`, `:357`;
   stage 4: 148–154 B held, `CF:51-53`). Nothing bounds the bytes; the count bounds (32 permits, 128 NTR threads) do not
   grow with H, so the number of rows needed to fill the heap, N_fill = H / (b·M), must stay below the number of rows
   the clients keep in flight. Stage 2's frozen heap-search rule keeps the per-read share constant:
   **M(H) = 10⁶ × H / 2,048 MiB** (`CF:162-163`; used at 4 / 8 / 15,872 MiB: 2·10⁶, 4·10⁶, 8·10⁶). At H = 31,744 MiB:
   **M = 10⁶ × 31,744 / 2,048 = 15,500,000** (PC: same value). Per-read share b·M / H = 141 B × 15.5·10⁶ / 33.29 GB =
   6.6 % (2 GiB, 10⁶: 141 MB / 2.147 GB = 6.6 %); N_fill ≈ 15.2 rows at every H; **margin over the threshold**:
   c / N_fill = 16 / 15.2 = 1.05 builders with c = 16 (up to 32 / 15.2 = 2.1 when timed-out reads keep building,
   ReadStage Active 28–31, `CF:360`, `:362`) — the same as T's at 2 GiB, by construction. Row at 31,744 MiB:
   141–150 B × 15.5·10⁶ = 2.2–2.3 GB (PC: 2.3 GB).
2. **Concurrency c = 16, not scaled** (c_T, `CF:386`; the heap search kept c = 16 at every H). The brief and PC: do not
   reduce readers (retried reads let the rows being built exceed c).
3. **Partitions P = 8, chunk 100,000, schema, CL, client timeout 60 s, retry rule, settle 10 s, sampler periods: not
   scaled.**
4. **Window (time cap): 180 s → 3,600 s from the first client.** Stage 2 used a fixed 180 s window at every heap.
   The time to the first OOME grew with H because each row takes ∝ M to build (`CF:375-377`): 7.3–13.5 s at 2 GiB,
   38.1 s at 4 GiB, 111–144 s at 8 GiB. Scaling the window by the same rule as M (∝ H / 2,048 MiB) gives
   180 s × 15.5 = **2,790 s**. PC's power fit t ≈ 10 s × (H / 2 GiB)^1.77 predicts ≈ 1,300 s (checked: 10 × 15.5^1.77 =
   1,280 s; at 15,872 MiB it gives ≈ 375 s, consistent with "no OOME up to ≈ 290–315 s"). The batch-B lesson (R13, U7, U8
   at the shipped heap: 95–1,024 s of GC service loss before the heap OOM) says a cap below ≈ 1 h can misread an OOM as
   service loss: 1,280 + 1,024 s ≈ 2,300 s already approaches 2,790 s. **CAP = 3,600 s** (the larger of the scaled
   window and 1 h; also U7's cap). The result is reported at 180 s (stage 2's window), 2,790 s (the scaled window) and
   3,600 s (`verdict.py` `oom_by_180`, `oom_by_2790`, `oom_by_3600`).
5. **No operation count** (the client loops until the cap, as stage 2's until its window).

**Where this design differs from the paper check.** None in the numbers above. PC's "≈ 14 overlapping rows fill the
heap" is ≈ 15 here (b = 141 B from the OOM dumps instead of 150 B). PC's guard advice (none or ≥ 52 GiB) is met with
80G, chosen to also hold a 31 GiB dump's page cache.

### 3.2 Control D-C (and why not stage 2's other controls)

- **Stage 2's matched control A (the same bytes as one blob, `CF:239`)** cannot be loaded at this size: the serialized set
  is 8 B × M + 4 = 124,000,004 B, above `max_mutation_size` = 16 MiB (`DatabaseDescriptor.java:898-899`, `Config.java:397`),
  so a single-blob `INSERT` would be rejected. Not run (stated, not chosen).
- **Control B (c = 8)** is not used: with retries the rows being built exceed c (ReadStage Active 28–31 at c = 16), so a
  lower c is not a reliable "low multiplicity" control at this heap (PC §4; brief).
- **D-C = stage 2's intervention I's shape** (`CF:240`, `:268`; survived 3/3 at 2 GiB with the same useful throughput as
  c = 8, V4): table `u3.r16m (k int, i int, PRIMARY KEY (k, i))`, the **same 15,500,000 ints per partition as clustering
  rows**, 8 partitions, `SELECT i FROM u3.r16m WHERE k = ?` with native paging 5,000 rows per page, each read consumes
  every page; same c = 16, same client, same budget, same cap 3,600 s. It is the documented alternative for unbounded
  items; the same items are read, only the per-read materialization is bounded by the page.

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1). Each a fresh node directory from the golden
data and a fresh JVM. No re-runs to chase an OOM; an INVALID run (budget flags, start failure, workload did not run,
cgroup kill before an OOME) may be re-run once as `<label>-rerun`, cause in RESULTS.md. **Cut-off: no run starts after
05:45 EST** (≈ 4.6 h after the start; the sequence would end by ≈ 07:00 EST); a run not started is recorded as not run.

| Arm | Load | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** | `s16m`, `set`, c = 16, CAP 3,600 s | 3 | **GC service loss from ≈ +60–300 s in 3/3, then a Java heap OOM inside the cap in ≥ 2 of 3, most likely between +600 and +2,400 s (central ≈ +1,300 s); low confidence** — the alternative is service loss only (no OOME by 3,600 s) | 16 builders × 2.2 GB = 35 GB > 33.3 GB heap, up to 32 with retries; no row can finish (a 10⁶-item read takes 3.1–3.5 s even at c = 8 with a full heap, `CF:333`, so a 15.5·10⁶ one takes ≫ the 5 s coordinator timeout); each Full GC frees only the transient garbage of the cell builders (≈ 345 B allocated vs ≈ 150 B held per item) and the live rows keep growing until a Full GC frees too little. Against: HS16Gx sat pinned at 15.83/15.87 GB for ≈ 230 s with Full GCs recovering ≈ 16 MB each. For: 40 GC threads here (32 on pc99) shorten each Full GC; U7 on pc75 OOMed 3/3 after 332–408 s of service loss | 0 reads completed; first Full GC ≈ +20–60 s; heap after Full ≥ 31,500 MiB from ≈ +100–300 s; StatusLogger `ReadStage` Active ≥ 16 (up to 32); client errors `ReadTimeout`/`OperationTimedOut` then `NoHostAvailable`/connection loss at death; `oom_kill` 0; if OOM: dump ≈ 31 GB with ≥ 14 rows (≥ 2·10⁸ `ArrayCell`, `SingleItemCellPath` ≈ `ArrayCell`), ≥ 14 threads in `UnfilteredSerializer` row builds, OOME thread in the replica row build (`CF:334`) |
| **D-C** | `r16m`, `rows` (paging 5,000), c = 16, CAP 3,600 s | 1 | **none: alive at the cap, no service loss** | each page is ≤ 5,000 rows (≈ 1 MB); same items per partition but bounded per request (I1–I3: peak post-GC ≤ 271 MB at 2 GiB, `CF:341-343`) | ≥ 100 complete reads of 15.5·10⁶ rows (one client alone: 172 s per read in the golden check; I1–I3: 6.1 s per 10⁶-row read at c = 16 → ≈ 95 s, so ≈ 95–400 s per read); heap after GC ≤ 2 GiB; max60 STW < 10 %; 0 errors; `GC.class_histogram` at the cap ≤ 0.5 GB live |

**Category prediction (low confidence):** `yes` (D-T 3/3, D-C 0/1) or `mixed / conditional` (1–2 of 3) about equally;
`no – service loss only` plausible (PC rated the likelihood 2/5).

## 5. Instruments (U independent of K)

K: none at defaults (no counter tracks these bytes; `LocalReadSize` metrics update only with read thresholds on,
`CF:127`). U, independent of K:

- **Heap (O1):** stage 2's unrotated `gc-pauses.log` (`-Xlog:gc`, every pause with heap before/after and duration;
  the shipped `gc.log` rotates 10 × 10 MB and keeps only the last part of an hour) → `verdict.py` (after-Full live,
  headroom, service-loss windows) and stage 2's `analyze.py`.
- **Holder at failure (O3, V5):** the shipped `-XX:+HeapDumpOnOutOfMemoryError` dump (≈ 31 GB), parsed on the node by
  stage 2's `hprof_histo.py` (instance counts of `ArrayCell`, `CellPath$SingleItemCellPath`, `HeapByteBuffer`, `byte[]`,
  `BTreeRow`; rows held ≈ `ArrayCell` / M; thread stacks with `UnfilteredSerializer` row builds / `ReadResponse` /
  `SelectStatement` frames, the OOME thread at `OutOfMemoryError.<init>`). All dumps are parsed after the series (in
  parallel, ≈ 0.57 M objects/s per parser on pc75 → ≈ 30 min per dump); at least D-T-1's is parsed in any case (stage 2's
  "≥ 1 dump per condition"). Each dump is deleted after its parse; the parse output is kept.
- **Survivors (O4):** `GC.class_histogram` at the cap after the clients stop (forces a Full GC; timeout 900 s), as stage 2.
  Not taken if an OOM banner was seen.
- **Endpoint timing (O2):** first OOME = hprof creation time (`stat %W`, D5) and a 1 s banner poll (`oomseen.txt`,
  fixed string `java.lang.OutOfMemoryError`); death time; StatusLogger lines (`ReadStage`/`Native-Transport-Requests`
  Active) in `system.log`.
- **Process (O5):** cgroup `memory.current`, `memory.events` `oom_kill`, `RssAnon`, every 1 s; `jvm.py snapshot` at ready
  (before the settle: forced GCs on the idle node; live heap, BufferPool direct, proc); `jvm.py proc` at the cap if alive.
- **Server concurrency (O6):** `nodetool tpstats` every 5 s (times out in a Full-GC storm, D4; StatusLogger covers it).
- **Budget:** `jcmd VM.flags`, `VM.command_line` at ready; `JVM Arguments` line of `system.log`.
- **Client (O7):** one line per read (start, end, outcome, count, bytes, error type).
- **Leftovers:** `jvm.py leftovers` after the series (and `ps -u`, `ss -ltn`).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies (t from the first client start):

- **INVALID**: `VM.flags` missing or without `MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; clients
  never started (node not ready); workload did not run (a client with no read line: stage 2's A1 test); cgroup
  `oom_kill` > 0 before the first OOME (or with none); the daemon died without an `OutOfMemoryError` line.
- **heap_OOM**: `java.lang.OutOfMemoryError: Java heap space` in `node.out`/`system.log` with t_oom ≤ CAP; t_oom = the
  earlier of hprof creation and the banner poll (else the death time). A2: the shipped `kill -9` may come later.
  A cgroup kill *after* the OOME (dump page cache) does not undo the endpoint; it is recorded.
- **vm_limit**: `Requested array size exceeds VM limit` without a heap-space line: recorded, **not counted** (owner ruling
  2026-12-10, `paper/a11-columns/vm-limit-cases.md`).
- **OOM_other**: another `java.lang.OutOfMemoryError` (e.g. `Direct buffer memory`) with t_oom ≤ CAP: not U3's endpoint.
- **service_loss**: no OOM endpoint by the CAP and some 60 s window ending at a pause end before the CAP has ≥ 90 % of
  wall time in STW pauses (stage 2's / the protocol's criterion), counting only the JVM's own pauses (not the
  instruments' forced GCs: `Diagnostic Command`, `Heap Inspection Initiated GC`, `Heap Dump Initiated GC`). An OOME after
  the CAP is reported (`oom_after_cap`) but not counted.
- **none**: otherwise.

Category (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; D-T 0/3 with all none (vm_limit counts as none) →
**`no – survives`**; 0/3 with ≥ 1 service_loss (rest none/vm_limit) → **`no – service loss only`**; anything else with 3
valid D-T and a valid D-C → **`mixed / conditional`**; fewer → `incomplete`. In every case RESULTS.md and filing.json
keep the statement that at the verified shape (M = 10⁶) the case is "no OOM by its own bound" (§3).

## 7. Harness and analysis scripts

Stage 2's `analyze.py`, `a2.py`, `hprof_histo.py` are used byte-identical; stage 2's `lib.sh`, `golden.sh`, `run-r.sh`,
`resume-lib.sh`, `u3client.py` are kept in `harness/stage2-orig/` with `harness/stage2-orig.sha256`. Adapted (header
comments list each change): `lib.sh` (= stage 2's `lib.sh` + `resume-lib.sh`), `golden.sh`, `run.sh` (= `run-r.sh`),
`u3client.py` (load/check commands added, `readers` unchanged). New: `verdict.py`, `kat.py`, `seq.sh`. measure-lib copied
to the node (`jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json` `1c1b295a6963…f6f5`).

### 7.1 Analysis scripts at freeze

Frozen 2026-12-18 01:48 EST (before any D-T or D-C run). Hashes: `run/harness.sha256` (the node copy
`a11-U3/harness/` is the one that runs; the local copy is identical). Known answers: `run/kat-prefreeze.txt` (on pc75).

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `b5ddb0526335adfa372c25a207a9cda455145894a3c4c30723bbb1763d12c9d8` | `kat.py`: 21 synthetic runs — heap OOM banner at +1,350 s after 1,300 s of back-to-back Full GCs / at +150 s / OOM line with death only / OOME after the cap during thrash / alive in thrash 40–3,600 s / alive, light GC / 40 s of thrash only / an instrument Full GC (59 s) before the cap and a JVM one after it / 15,872 MiB flags / no `vm.flags` / no `CLIENTS start` / no client lines / cgroup kill before any OOME / cgroup kill after the OOME / VM-limit only / VM-limit + heap space / direct OOM / `CompileCommand … Ljava/lang/OutOfMemoryError` line only / dead without OOM / malformed+NA (garbage GC and memory lines, empty GC log, histogram without Total) / histogram parse | heap_OOM (t 1,350, `oom_by_180` false, `oom_by_2790` true) / heap_OOM (`oom_by_180` true) / heap_OOM (t = death 700) / service_loss (`oom_after_cap`) / service_loss (≥ 3,400 s) / none / none / none / INVALID ×5 / heap_OOM / vm_limit / heap_OOM / OOM_other / none / INVALID / none (max60 null) / none (`ArrayCell` 232,000,000, Total 31,000,000,000) | 21/21 ✓ |
| `verdict.py category` | same | 11 combinations: 3 OOM + C none / all none / 2 SL + 1 none / 3 SL + C SL / SL, vm_limit, SL / 1 OOM + 2 SL / 3 OOM + C OOM / OOM, OOM_other, OOM / 2 OOM + INVALID / no C / C INVALID | yes / no – survives / no – service loss only ×3 / mixed ×3 / incomplete ×3 | 11/11 ✓ (KAT 35/35 in total with the 3 rows below) |
| `analyze.py`, `a2.py` (stage 2, unchanged) | `ed1738461b58…f1b393a`, `aad590856038…4b21e95212` | 3 fixtures (OOM after thrash, alive thrash, malformed); real IC-set, IC-rows | runs, prints `RUN`/`OUTCOME`; IC: survived | rc 0 ×3 ✓; IC-set `survived`, 13,123 reads ok, 131,230,000 items (= 10,000 each); IC-rows `survived`, 1,633 reads, 16,330,000 rows (= 10,000 each); `A2OUTCOME survived` ✓ |
| `hprof_histo.py` (stage 2, unchanged) | `c46bc66f9636…5b0016c397` | real `jcmd GC.heap_dump` of the IC-set JVM at 31,744 MiB during the reads (135.8 MB) vs that JVM's `GC.class_histogram` 40 s later | same instance counts | `BTreeRow` 1,823 = 1,823; `String` 213,424 vs 213,704; `HashMap$Node` 88,204 vs 88,200 ✓ (byte column overstated, 8-byte ids, as stage 2 noted); 1,153,044 objects in 2.03 s, 150 MB RSS (≈ 0.57 M objects/s → ≈ 30 min for a 31 GB OOM dump) |
| `run.sh`, `lib.sh`, `golden.sh`, `u3client.py`, `seq.sh` (adapted / new) | `80646d8074dd…2136fa7`, `4ae0af54655e…1645e984`, `8aa8e875f5a8…954ae7537`, `f75b9b6f8b83…3f72d1a`, `189a13657234…0efa0c` | real instchecks **IC-set** (`sz` 8 × 10⁴, `set`, c = 2, CAP 60 s) and **IC-rows** (`rz` 8 × 10⁴ rows, `rows`, c = 2, CAP 60 s) at the default budget (not readings; guard 64G then, 80G frozen) | valid; flags 31,744 / 15,872 MiB; reads with the right counts; samplers and GC log written; nothing left | `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `ParallelGCThreads=40`, `ConcGCThreads=40`, G1, 16 MiB regions, `+HeapDumpOnOutOfMemoryError`; `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` in JVM Arguments; snapshot at ready: live heap 79.2 MB, RssAnon 34.75 GB; endpoint `none` ×2 (verdict valid); `daemons_left=0` ✓ |

Fixes before the freeze (no reading existed): the first shake lifetime died at start (`env MAX_HEAP_SIZE=2G -u …`: `env`
options must come before assignments; fixed in `lib.sh`, kept as `shake-fail1/`); `verdict.py` then excluded the
instruments' forced GCs and pauses after the CAP from the service-loss windows, and fell back to the death time when no
OOME instant exists (KAT rows added). The golden load's first `loadsetp` had 7 of 1,240 appends end in a client
`WriteTimeout` (code 1100; on a single node the mutation is usually still applied); the full append series was run once
more (set adds are idempotent: the stored set is the same; 26 of its 1,240 also timed out) and the result was counted
after compaction, offline: `sstablepartitions -m -t 0` on the single compacted `s16m` SSTable gives **cellCount
15,500,000 in each of the 8 partitions** (155.5–156.1 MB each; `run/golden/sstablepartitions-s16m.csv`; with the tool's
default 256 MiB heap it died with `OutOfMemoryError: Java heap space` in `UnfilteredSerializer.readComplexColumn`, the
same row build, so it was run with `MAX_HEAP_SIZE=8G`). `r16m`: 1 SSTable, `sstablemetadata` totalRows 124,000,000,
and a paged read of k = 0 returned 15,500,000 rows in 172 s (one client). `s16m`: 1 SSTable, 499.0 MB; `r16m` 549.9 MB;
golden copy 1.05 GB. The golden `check s16m set 0` (one read, no other load, 24G heap) ended in `ReadTimeout` (5 s
`read_request_timeout`): a single 15.5·10⁶-item read cannot finish inside the shipped timeout on this node, so in D-T
every read times out and is retried (as at 2–16 GiB, where no read finished). Load lifetime log: `run/golden/`.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a band, rule, cap, script or mapping is an owner call
(frozen output kept beside the new one, listed in `filing.json` `owner_calls`).
