# C6 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 ≈ 19:45–20:40 MST (21:45–22:40 EST) by a fresh worker that did not design, run or analyse C6's stage 2 or
3-b. Node `pc34` only (lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 C6 (A11 default-heap batch B; node pc34;
2026-12-17T21:39:33-05:00)`, held by the coordinator, untouched); run data `pc34:/mydata/jingsong-oom/a11-C6/`. Final place of
this file: `experiments/OOM-exp/cassandra/default-heap/C6/`.*

Case: [C6 case file](../../cases/memtable_heap_space-slab-region--written-table-multiplicity/memtable_heap_space-slab-region--written-table-multiplicity.md)
(stage 2: true positive, `verified-OOM · deployment`, mixed — bypass by accounting omission + unprotected configuration; T 3/3 at
2,048 MiB with M = 2,500 tables, 1/1 at 4,096 MiB with M = 4,500; C 3/3 and I 3/3 survive at 2,048 MiB); stage 3-b:
[`../../stage3b-client-trigger/C6.md`](../../stage3b-client-trigger/C6.md). Why this arm: [`../README.md`](../README.md). Shape
followed: [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md) and the A17 sibling
[`../B25/DESIGN.md`](../B25/DESIGN.md) (the same holder class: 1 MiB slab regions). Input: the paper check of 2026-12-17
(`~/a11-batchB/paper-check/C6.md`, no runs), verified below.

## 1. Question

Does C6's verified OOM — a DDL role creates M tables (`ks.t0 … ks.t<M−1>`, one keyspace, RF 1) and writes one 1 KiB row into
each table in turn at 100 rows/s; under the shipped `memtable_allocation_type: heap_buffers` every written memtable holds a whole
1 MiB on-heap slab region (`SlabAllocator.java:51`, `:139`) while the memtable pool is charged only ≈ 1.5 KiB, the cleaner sees
only the counted bytes, no age flush runs (`memtable_flush_period_in_ms` 0) and the table-count guardrail ships off (−1), so the
regions plus ≈ 0.32–0.34 MiB of per-table schema/metrics heap fill the heap until `java.lang.OutOfMemoryError: Java heap space`
— hold at Cassandra 5.0.9's **real shipped default budget**, i.e. heap **31,744 MiB** and direct **15,872 MiB** as
`conf/cassandra-env.sh:51-67` resolves them under the shipped G1 on a node with ½ RAM > 31,744 MiB?

**Where the README's "reading so far" comes from (traced before running).** The A11 draft marks C6 "not run at default"
(paper check §1). The case file's readings are all at hand-set heaps: `H2-T-1..3` (arm **T**, the verified test arm, 2,048 MiB,
M = 2,500; OOM after N_OOM = 1,044 / 1,040 / 1,041 tables), `H2-C-1..3` (arm **C**, the matched control, survived), `H2-I-1..3`
(intervention, `unslabbed_heap_buffers`, survived), `D8` (diagnostic, 8 GiB, no OOM planned) and `H4-T-1` (arm T at 4,096 MiB,
M = 4,500, OOM after 2,333; the rest of the 4 GiB set was lost to a site outage). The only 31,744 MiB mention is what
`cassandra-env.sh` "would resolve" on pc91 (case §2.3). No run at the shipped heap exists, and no diagnostic arm is behind any
number used here: the relation used for scaling comes from arm T (2 and 4 GiB) and D8 (calibration only).

## 2. What is identical to the stage-2 verified test arm (T) and matched control (C)

- **Build:** Cassandra 5.0.9 unpatched: `pc34:/mydata/s4/cassandra-base` copied (`cp -a`) to
  `/mydata/jingsong-oom/a11-C6/cassandra` (base never touched); `git describe --tags` = `cassandra-5.0.9`; jar
  `apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `c9caf71d…0659b234` (pc34's own build of the same tag; stage 2's pc91 jar was
  `960c9a00…2708d66`, a per-node build timestamp difference, as in A17 B25/C9). No patch, agent or Byteman. OpenJDK 11.0.33.1
  full JDK (`jcmd`, `javac` are JDK 11 on pc34: the B19 quirk does not apply; checked).
- **Harness:** stage-2 `client.py`, `run.py`, `analyze.py`, `hprof_scan.py`, `Jmx.java`, `HoldRegions.java`,
  `instrument-check.sh` (originals in `harness/stage2-orig/`), changed only where marked `A11` (§3, §4, §8); `verdict.py`,
  `ka_test.py` new; measure-lib `jvm.py`, `JmxAttach.java`, `systems.json` copied unchanged.
- **Topology and config:** one node, RF 1, address `127.0.9.1`, native 9042, storage 7000, JMX 7196 (stage 2's; all free on
  pc34); yaml diff = `cluster_name: c6`, `listen_address`/`rpc_address`/seeds, the five run directories under
  `/mydata/jingsong-oom/a11-C6/run/`; `JMX_PORT="7196"`; nothing else (`yaml.diff`, `env.diff` per lifetime). **Every capacity
  setting at its shipped default (V6)**, read back per lifetime from `system_views.settings` and checked by `run.py`:
  `heap_buffers`, `memtable_heap_space` = `memtable_offheap_space` = heap/4, cleanup 0.33333334, 2 flush writers,
  `commitlog_total_space 8192MiB`, `num_tokens 16`, table guardrails −1, `memtable_flush_period_in_ms` 0 (table default).
  Shipped JVM options and GC log (`jvm-server.options`, `jvm11-server.options`: G1, `G1HeapRegionSize=16m`,
  `G1NewSizePercent=50`, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`; `cassandra-env.sh`: `OnOutOfMemoryError="kill -9 %p"`,
  `-Xlog:gc…:filecount=10,filesize=10485760`); `CASSANDRA_HEAPDUMP_DIR` = the lifetime's `run/dump`.
- **Schema:** the template method of stage 2 §2.5 step B: one build lifetime runs `client.py schema 0 <M−1>`
  (`CREATE KEYSPACE IF NOT EXISTS ks … SimpleStrategy 1`, `CREATE TABLE IF NOT EXISTS ks.t<i> (k int PRIMARY KEY, v blob)`,
  shipped table options), histograms at checkpoints, `nodetool drain`, stop, copy `data commitlog hints saved_caches cdc_raw` to
  `tmpl/T<M>/`; every measured lifetime restores that copy into a fresh `run/`.
- **Trigger and client (arm T):** `client.py spread 1 M−1 100 8`: one row `k = 1`, `v` = 1,024 random bytes into each of
  `ks.t1 … ks.t<M−1>` in order, bundled Python driver, protocol 4, CL ONE, unprepared statements, ≤ 8 in flight, 100 rows/s,
  request timeout 120 s, failed rows retried in further passes (≤ 5 passes), stop at the end or after 60 s with no successful
  write. **Matched control (arm C):** `client.py fill t0 1 M−1 100 8`: the same M − 1 rows (same size, rate, concurrency, client
  path) all into `ks.t0`, so bytes, requests and schema (L0) match and only the number of memtables holding a region differs.
- **Lifetime steps:** fresh `run/` + restored template; start; read-back; table count = M; `s0` (20 s idle, sampler and RSS
  loop on, 10 s, two `GC.class_histogram`: **L0** = second total, 10 s); workload; OOM path (wait for the shipped dump and
  `kill -9`, scan the dump, delete it) or surviving path (10 s, two histograms = **U_end**, end dump + scan in the first lifetime
  of an arm). Instruments: 1 s JMX sampler (`Jmx.java poll`: heap, old gen and its `CollectionUsage`, GC counts/times, **K** =
  `AllMemtablesOnHeapDataSize`, `BlockedOnAllocation`, MutationStage completed/pending, dropped mutations), RssAnon + scope
  `memory.events` 1 s, `gc.log`, `system.log`, `stdout.txt`, `client.csv`/`acks.csv`, `hprof_scan.py` (count of
  `byte[1048576]` = U(D1), totals, thread traces with `SlabAllocator`/`OutOfMemory`).
- **Endpoint definitions and outcome rows:** stage-2 §2.6–2.7 and A6 (N_OOM = rows acknowledged at or before the dump file's
  birth time), restated in §6.

## 3. The one change: the budget

`run.py` launches `bin/cassandra` with **`MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`, `JVM_OPTS`, `JVM_EXTRA_OPTS`
removed from the environment** and no `-Xmx`/`-XX:MaxDirectMemorySize` anywhere, so `cassandra-env.sh:51-67` resolves: G1 →
`heap_limit` 31,744; ½ × RAM (pc34: 257,829 MiB / 2 = 128,914) > 31,744 → **heap 31,744 MiB, direct 15,872 MiB**. `run.py`
refuses a lifetime (FAIL) unless the command line carries exactly one `-Xmx` and one `-XX:MaxDirectMemorySize`, namely
`-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`, `jcmd <pid> VM.flags` reads `MaxHeapSize=33285996544` and
`MaxDirectMemorySize=16642998272` with `+UseG1GC`, and the launch environment holds none of the five variables
(`jvm-cmdline.txt`, `vmflags.txt`, `launch-env-budget-vars.txt`, `summary.json` `start`). **Confirmed before the freeze** in the
build lifetime `B-T27000` and the instcheck (§8): exactly these values.

Heap-derived shipped defaults follow the budget by themselves (read back, not changes): `memtable_heap_space` =
`memtable_offheap_space` = **7,936 MiB** (C), cleaner at C/3 = 2,645 MiB counted; key cache 100 MiB (cap), counter cache 50 MiB,
prepared-statement cache 124 MiB (unused: unprepared statements).

**Environment-only differences from stage 2 (none is a capacity setting):** node pc34 (`node0.jason92-331069`, 2 × E5-2660 v3,
40 CPUs, 251 GiB, Ubuntu 22.04, kernel 5.15.0-203, `/mydata` 754 GB on a rotational disk) instead of pc91 (32 CPUs, 125 GiB);
`cassandra-env.sh` sets `ParallelGCThreads`/`ConcGCThreads` from the CPU count (40 vs 32; GC speed only); run root
`/mydata/jingsong-oom/a11-C6`; the node scope is the same `systemd-run --user --scope -p MemorySwapMax=0` safety guard as stage
2 with `MemoryMax=48G` (stage 2: heap + 6 GiB; here heap + 17 GiB because the pre-touched 31 GiB heap, G1's own structures
at this heap and the ≈ 0.13 MiB per table of non-heap seen between 2,500 and 4,500 tables must not reach it; it must not bind:
`oom_kill` 0 is a validity check); the start refuses below 80 GiB `MemAvailable` (stage 2: 30 GiB); one measure-lib
`jvm.py snapshot` right after start (forces full GCs on the idle node, before `s0`); **the schema-template build runs with its
run directory on tmpfs** (`/dev/shm/c6a11-build`, only for the build lifetime): on pc34's rotational `/mydata` each `CREATE
TABLE` took ≈ 1.5 s (every schema change flushes `system_schema` and recomputes the schema digest over all of it,
`DefaultSchemaUpdateHandler.apply` → `SchemaKeyspace.calculateSchemaDigest`; aborted build `B-T27000-hdd-aborted`, 67 tables in
≈ 100 s), on tmpfs ≈ 47 ms rising by ≈ 0.03 ms per existing table (as on pc91: 49 → 88 ms over 2,500); the template it produces
is the same drained on-disk schema, copied to `/mydata`, and every measured lifetime runs on `/mydata` as stage 2 did. During the
build a second client created `ks.t18000 … t18399` in parallel for ≈ 2 min to test whether concurrent DDL is faster (it is not:
the schema update is serialized, `DefaultSchemaUpdateHandler` lock); those 400 tables are part of the template (same DDL, same
options), and the build's checkpoint table counts below include them. A shakedown on a second address (`127.0.9.2`, JMX 7197,
tmpfs, 300 tables, `IC0-1`) tested the harness end to end while the build ran (not a reading).

## 4. Scaling of the load and the caps (written before the first run)

Stage 2 kept the per-table load fixed (one 1 KiB row per table at 100 rows/s, ≤ 8 in flight) and scaled **one thing with the
heap: the table count M of the template** (2,500 at 2,048 MiB, 4,500 at 4,096 MiB), chosen by its frozen gate (§2.4): the test
must be able to run the heap out before the tables run out, with a margin, and the control must keep a margin:

  L0(M) + (M − 1) × r ≥ 1.10 × H   and   L0(M) ≤ 0.60 × H,   L0(M) = B0 + b × M,

with r = 1.000 MiB of live heap per written table (D8: slope 1.000 MiB `[B`, total 1.001; case §3.4), B0 = idle live heap,
b = per-table schema/metrics heap. **Rule (frozen): M = the smallest multiple of 1,000 with
M ≥ (1.10 H − B0 + r) / (b + r)**, b = least-squares slope of the build checkpoints' histogram totals against the table count
present at each checkpoint (all checkpoints up to the one at which the rule is applied), B0 = the build's `n0` histogram total.
The gate is then checked again on the measured `L0` at `s0` of the instcheck at M (before the freeze); if it fails, the template
is extended by 1,000-table steps until it holds (a template can grow, not shrink).

**Values (verified against the source and the stage-2 readings; paper check: 27,000 with b = 0.316):**

| Quantity | Stage 2 | Here | Source |
|---|---|---|---|
| H | 2,048 / 4,096 MiB | **31,744 MiB** (read from the JVM) | `cassandra-env.sh:51-67`; `vmflags.txt` |
| r | 1.000 MiB (D8) | 1.000 MiB | case §3.4 D8 table |
| B0 | 62.0 MiB (shakedown) / 61.8 MiB (B-T2500 `n0`) | **63.7 MiB** (`B-T27000` `n0` = 66,813,904 B) | `logs/B-T27000/summary.json` |
| b | 0.316 (0–2,500) / 0.342 (2,500–4,500) MiB per table | **0.3429 MiB per table** (least squares over the 9 checkpoints at 0, 3,400, 6,400, 9,400, 12,400, 15,400, 18,400, 21,000, 24,000 tables: 63.7 … 8,228.2 MiB; [`run/rule-M.txt`](run/rule-M.txt)) | `logs/B-T27000/summary.json` `hist n*` |
| M (rule) | 2,500 / 4,500 | **26,000** = ceil₁₀₀₀((34,918.4 − 63.7 + 1) / (0.3429 + 1)) = ceil₁₀₀₀(25,956); applied at the 24,000 checkpoint (22:00 MST); the build was then stopped after `ks.t25999` (`harness/stopbuild.sh`, `run.py buildfinish`); one more `CREATE TABLE` (`ks.t26000`) was already in flight, so template `T26000` holds **26,001** tables (`tablecount_end`, 26,001 table directories, 0 sstables; histogram 8,974.3 MiB) | `logs/B-T27000-finish/summary.json`, `logs/stopbuild.out` |
| Gate at s0 of the instcheck | 923 + 2,499 ≥ 2,253 ✓; 923 ≤ 1,229 ✓ | `IC-1` at 26,001 tables: L0 = 8,917.8 MiB; 8,917.8 + 26,000 = 34,917.8 **< 34,918.4 ✗** (by 0.6 MiB); 8,917.8 ≤ 19,046 ✓. By the rule the template was **extended by 1,000 tables** (`B-T27001`: restore T26000 on tmpfs, `schema 26001 27000`, drain, copy) → **M = 27,001** (the paper check's 27,000 + the in-flight table); predicted L0(27,001) ≈ 8,917.8 + 0.343 × 1,000 ≈ 9,261 → 9,261 + 27,000 = 36,261 ≥ 34,918 ✓, 9,261 ≤ 19,046 ✓. **`run.py` checks the gate on each lifetime's own `s0` L0 and fails the lifetime (INVALID) if it does not hold**. `B-T27001` (22:33–22:50 MST): 26,001 → 27,001 tables in 790 s, histogram 8,756.9 → 9,323.8 MiB, 27,001 table directories, 0 sstables after drain | `logs/IC-1/summary.json` `L0`; `logs/B-T27001/summary.json`; `run.py` `gate` |
| Rows written: T `spread 1 M−1`, C `fill t0 1 M−1` | 2,499 / 4,499 | **27,000** | — |
| Workload cap (client, `C6_LIMIT_S`) | 15 min at M = 2,500 | 900 s × M / 2,500 = **9,720 s** (the write time grows with M at the fixed rate; 270 s of sending at 100 rows/s) | `client.py` |
| Node must serve within | 600 s (start took 27 s at 2,500, 37 s at 4,500) | **1,800 s** (start at 26,001 tables measured in `IC-1`: **153 s**, incl. pre-touching the 31 GiB heap; 600 s × M/2,500 would be ≈ 1.8 h, a cap that only matters if start hangs, so a fixed generous cap ≈ 12 × the measured start is used) | `IC-1` `start.up_s` |
| Wait for an OOM after the client stops with the node alive | 300 s | **1,200 s** (≥ the 600 s the paper check asks for. Stage 2 waited 7.5 × its observed thrash (300 s vs ≈ 40 s of back-to-back 0.3 s Full GCs at 2 GiB); scaled by the Full-GC time, which grows with the live set (× 15.5 from 2,048 to 31,744 MiB), the thrash would last ≈ 620 s, so 1,200 s keeps ≈ 2 × that. 300 s × M / 2,500 = 3,240 s was not used: three D-T runs would not fit the brief's time budget; if a D-T run is still alive at 1,200 s this is stated as the limit of the reading) | — |
| Wait for the dump + `kill -9` after the JVM stops answering | 180 s | **1,200 s** (a ≈ 31 GB dump on a rotational disk: 97–136 s in A17 B25) | — |
| Rate, row size, in-flight, passes, stall rule (60 s), request timeout | 100/s, 1 KiB, 8, 5, 60 s, 120 s | unchanged (not heap-derived) | `client.py` |

A D-T lifetime that writes all M − 1 rows, or stops on the stall rule and survives the 1,200 s wait, is a result ("no OOM
within M − 1 tables / the wait"): its heap after the last Full GC, the STW share, K, the stall histogram (if the JVM answers
within 120 s) are recorded and the node is killed. No retries to chase an OOM.

**Disk/memory check:** a ≈ 31 GB dump per D-T lifetime on `/mydata` (714 GB free), scanned (≈ 0.85 M records/s measured on a
1.5 GB dump of the build node, ≈ 4–5 min at this size) and deleted before the next lifetime; the template is small (empty tables).
RAM: node ≈ 35 GiB RSS (pre-touched heap) + client/sampler < 1 GiB, of 251 GiB.

## 5. Arms, order, predictions (before any reading)

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1), one at a time by `seq.sh`, each from a clean start (fresh `run/`, fresh JVM,
the template restored). Commands: `run.py life DT-n T T<M> <M>`, `run.py life DC-1 C T<M> <M>`. Stop rule: no lifetime starts
after 01:40 MST (≈ 6 h after this work began, brief); what is not run is recorded.

**Arithmetic.** Stage 2's T arm failed at (L0 + N_OOM × r) / H = 0.959–0.961 (2,048 MiB, 3/3) and 0.96 (4,096 MiB: 1,614 + 2,333 =
3,947); the stage-2 dumps held N_OOM + 27–31 regions (system tables). At H = 31,744 MiB and L0(27,001) ≈ 9,261 MiB:
**N_OOM ≈ 0.96 H − L0 ≈ 21,200** written tables, at ≈ 212 s after the first row plus the Full-GC thrash; U(D1) at the
OOM ≈ N_OOM MiB ≈ 2.7 × C; K ≈ size-estimates rows (`IC-1` s0: 821 MB at 26,001 tables, ≈ 32 KB per table as in stage 2) +
N × 1.5 KiB ≈ 0.85 GB ≈ 0.1 C, far below the C/3 cleaner and the C refuse limit (bypass: U > C with K ≤ C). The pool cleaner, if it fired, would
flush the largest counted memtable (`system.table_estimates`), not the one-row user tables. The commit-log trigger (8,192 MiB)
is not approached (≈ 30 MB of user mutations).

| Arm | Runs | Prediction (reason) |
|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 | **Java heap OOM 3/3** (`java.lang.OutOfMemoryError: Java heap space` → `Dumping heap` → `Heap dump file created` → `kill -9` in `stdout.txt`), before all M − 1 tables are written; `oom_kill` 0. P2: (L0 + N_OOM) / H ∈ [0.70, 1.02] (stage-2 band) and N_OOM ∈ [18,000, 25,000] (central 21,200). P3: dump `byte[1048576]` count ∈ [0.90, 1.10] × N_OOM + 100 and bytes > 1.5 C (11,904 MiB); K at the last valid sample before the dump ≤ 0.25 C (1,984 MiB; stage 2's 0.02 C missed the size-estimates rows, case §4); `BlockedOnAllocation` Δ 0; no `Enqueuing flush of ks.` line. The holder scales with written tables, not with the heap, so nothing in the mechanism changes at the larger heap. **Competing risk: GC service loss** (§6): the regions are pinned one per applied write and ≈ 9 GiB of the live set is small schema/metrics objects, so each Full GC at 31 GiB lasts seconds; the client's 60 s stall rule can end the load while the heap is full (paper check §4). The closest analog (A17 B25: slab regions at 85 % of this heap) ended in heap OOM 3/3 with old-GC share 0.69–0.78. Recorded either way; the category follows §7. |
| **D-C** matched control (V2, one run) | DC-1 | Survives: all M − 1 rows acknowledged into `ks.t0`, no OOM, `oom_kill` 0; U_end ≤ L0 + 0.05 H (stage 2: L0 + 4.4 MiB for 2,499 rows; here ≈ L0 + 40–60 MiB for 27,000 rows of ≈ 1.5 KiB counted, one memtable); end dump `byte[1048576]` ≤ 200 (one memtable's ≈ 40 regions + system tables); STW share < 0.90. |

## 6. Endpoint definitions (stage-2 §2.6–2.7, unchanged; the A11 rules added)

- **Heap OOM (claimed endpoint):** `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt` + the shipped heap dump + JVM
  death (`kill -9 %p`; HotSpot's kill leaves no `system.log` line, stage 2 A3). N_OOM = rows acknowledged at or before the dump
  file's birth time (A6). Thrower from the dump's thread traces (A3).
- **VM-limit error** (`Requested array size exceeds VM limit`): recorded, **not** counted as a heap OOM (owner ruling
  2026-12-10, `paper/a11-columns/vm-limit-cases.md`). Other OOM kinds, death without an OOM line: competing. Kernel/cgroup kill
  (`memory.events` `oom_kill` > 0): competing (the scope must not bind).
- **GC service loss** (owner 2026-12-10: its own outcome, not an OOM): ≥ 90 % of wall time in stop-the-world GC over a 60 s
  window (protocol default; stage-2 §2.7 row 3), computed from **every** pause line of the lifetime: `gcpause.log` follows the
  shipped `gc.log` by name from the JVM's start (`tail -F | grep Pause…`; reads a file, does not touch the JVM), because the
  shipped 10 × 10 MB rotation with `heap*=trace` keeps only minutes at this heap (A17 B25 lesson); a pause counts by its
  overlap with the window (end time minus duration). Judged only after the 1,200 s wait (§4).
- **None:** all M − 1 rows written and acknowledged, or the client stopped and the node survived the wait.
- **U independent of K (V3):** U(D1) = the dump's `byte[1048576]` count (`hprof_scan.py`, known-answer checked), plus old-gen
  `CollectionUsage` and the heap after each Full GC; K = `AllMemtablesOnHeapDataSize` (JMX) and `BlockedOnAllocation`.
- **Histogram at failure (V5):** the JVM is gone after the shipped `kill -9`, so the class histogram at failure is computed from
  the OOM dump (`hprof_scan.py` `class_hist`, top 40 classes by shallow bytes); the dump is analysed on the node and deleted.

## 7. Verdict mapping (`verdict.py`, applied mechanically to `analyze.py` output)

Per lifetime: **INVALID** if analyze failed, `FAIL` or no `DONE`, the budget is not heap 31,744 / direct 15,872 MiB from
`VM.flags`, command-line flags/scope/budget variables differ, settings read-back failed, the arm is wrong, the table count ≠ M,
fewer than 50 rows acknowledged in the first 10 s (stage-2 first-trigger check), any `Enqueuing flush of ks.` line, `system.log`
missing, or an `ERROR` line in `system.log` before the endpoint reference (the start of the first Full GC, else the dump's birth;
stage-2 validity "no ERROR before the endpoint"); else **KERNEL_KILL** (`oom_kill` > 0); **HEAP_OOM** (an OOM record and a
`Java heap space` line); **COMPETING** (VM-limit line only / other OOM / death without an OOM line); **NONE**, with flags
`gc_loss` (STW share ≥ 0.90), `all_written`, `stalled`. Category: **yes** = 3 valid D-T, 3/3 HEAP_OOM, D-C NONE; **no – survives**
= 3 valid D-T, all NONE, no `gc_loss`; **no – service loss only** = 3 valid D-T, all NONE, ≥ 1 `gc_loss`; **mixed / conditional**
= anything else. The holder readings (P2, P3) are reported against §5 but do not change the category.

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). `ka_test.py` builds synthetic lifetime folders — **P** pass (3 × heap OOM with N_OOM 21,400 /
21,500 / 21,600, L0 9,000 MiB, 40 Full GCs of 3 s every 6 s; D-C survives), **F** fail (3 × all rows written), **S** (as F with
DT-2 stalled under 9.5 s Full GCs every 10 s for 300 s), **V** (DT-1 VM-limit line only), **M** malformed/NA (garbled
`gcpause.log`, missing `rss.csv` and `system.log`, heap 15,872 MiB, a `FAIL` summary, an empty folder), **E** (an `ERROR` line
before the first Full GC) — and checks `analyze.py` and `verdict.py`. `instrument-check.sh` is stage 2's known-answer check of
`hprof_scan.py` (a JVM holding 40 × `byte[1048576]` + 40 × `byte[1048575]`, `jcmd GC.heap_dump`). Real pre-freeze instcheck at
the default budget: **`IC-1`** = `run.py life IC-1 T T26000 26001 300` (the first template, 300 rows spread, survives: start time,
read-back, budget, L0 for the gate, end histograms, end dump + scan; not a reading); before it, the shakedown `IC0-1` (300-table
template, 200 rows, second address) found one bug, fixed before `IC-1`: `analyze.py` counted the JVM's startup `CompileCommand`
line (`…forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V`) as an OOM record; it now counts only `OutOfMemoryError: <kind>`
lines (KA check added).

Known-answer and instcheck outputs: [`run/ka-test-local.txt`](run/ka-test-local.txt) and
[`run/excerpts/ka-test-node.txt`](run/excerpts/ka-test-node.txt) (**KA PASS 36/36** locally and on pc34),
[`run/excerpts/instrument-summary.txt`](run/excerpts/instrument-summary.txt), [`run/excerpts/IC-1/`](run/excerpts/IC-1/) (IC-1 ran
2026-12-17 22:23–22:32 MST), [`run/ic1-verdict-as-DT.txt`](run/ic1-verdict-as-DT.txt).

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `analyze.py` (stage 2 + A11) | `61dc4a6b94eeee789fd24ef91d87d7726a4452d0b44bbbac6ee2024ea12812f5` | P / F / S / V / M / E synthetic sets | N_OOM 21,400 / 21,500 / 21,600 from acks before the dump birth; P2 ratio 0.961; STW share 0.50 (P), < 0.02 (F), 0.95 (S DT-2); heap after last Full GC 31,690; garbled `gcpause.log` → no crash; missing `rss.csv`/`system.log` → None; empty folder → error object; startup `CompileCommand` line not an OOM / **same** |
| | | real `IC-1` (default budget, 26,001 tables, 300 rows) | heap 31,744 / direct 15,872 from `VM.flags`; flags, scope, settings ok (`memtable_heap_space 7936MiB`), tables 26,001, up 153 s; L0 8,917.8 MiB; 300/300 acked, 300 in the first 10 s; U_end − L0 = 300.4 MiB (1.00 MiB per written table, as D8); end dump 409 regions (300 + 109 of the system tables' counted memtables, K 821 MB); 23 pauses, STW share 0.099; ERROR 0; `oom_kill` 0; RssAnon 33.8 GB / **same** |
| `verdict.py` (new) | `c807020d812a9fe37a43eff3055146a2c9b0d922a0264f895c51f0ace6c3511d` | P | HEAP_OOM × 3 + NONE → **yes** / **same** |
| | | F | NONE × 4 → **no – survives** / **same** |
| | | S | NONE × 4, `gc_loss` on DT-2 → **no – service loss only** / **same** |
| | | V | COMPETING (VM-limit) + HEAP_OOM × 2 → **mixed / conditional**, 2/3 / **same** |
| | | M | INVALID (system.log missing), INVALID (budget 15,872), INVALID (FAIL), INVALID (analyze error) → **mixed / conditional** / **same** |
| | | E | INVALID (ERROR before the first Full GC) → **mixed / conditional** / **same** |
| | | real `IC-1` as a D-T run | NONE, `all_written` / **same** |
| `ka_test.py` (new) | `ce75b87b523ac35b5e0bcac7ad88c4427b0bbe7b55a97627e8617f98c5408f23` | — | KA PASS 36/36 |
| `hprof_scan.py` (stage 2 + A11 class histogram) | `92ff37911fac386e184a1ff76f4e669cb9de842d47f1ca0cdd2cfd45268c6cb2` | `instrument-check.sh` (40 × `byte[1048576]` + 40 × `byte[1048575]`) | 40 / 40 → ok / **region_arrays 40, near_region_arrays 40, ok**; `class_hist` `[B` 7,139 |
| | | 1.5 GB dump of the build node (2,600 tables) | speed / **18.7 M records in 22 s** |
| | | `IC-1` end dump (12.3 GB) | regions = 300 written + system / **409 in 187 s** |
| `instrument-check.sh` (stage 2, paths) | `da14d63a6398ad4b033024fc6a5e4ad7de7a1c17ee019ce086aab9c7766e6edb` | — | ok |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | `IC-1` `snapshot` right after start | works on pc34's JDK 11 / **live heap 8,559.8 MB, BufferPool direct 75.5 MB, mapped 80.1 MB, RssAnon 35.4 GB** (NMT off as shipped) |

Run scripts (not analysis): `run.py` `8158315dce81991579d4c979820b6b5ad007cb639c2931c42b07ac7bf867dfab` (IC-1 ran with the version
before the per-lifetime gate check of §4 was added; nothing else changed), `client.py` `ba0cd573…657d` (stage 2 + `C6_LIMIT_S`),
`seq.sh` `2d161398…41bf2`, `stopbuild.sh` `596b40b1…a7`, `excerpt.sh` `8892e1d9…edf8`; `Jmx.java` `e645d03f…66005` and
`HoldRegions.java` byte-identical to stage 2. The node copy (`/mydata/jingsong-oom/a11-C6/h/`) equals `harness/` file for file
(sha256 compared before the freeze, [`run/harness-sha256.txt`](run/harness-sha256.txt)).

## 9. Resources and time

pc34 alone (lock). One node JVM at a time in the measured lifetimes (≈ 35 GiB RSS) + client + sampler; the shakedown instance
(`127.0.9.2`) ran only during the build. Time: template build ≈ 3–3.5 h (quadratic DDL cost, §3); instcheck ≈ 15 min; D-T ≈
start (≈ 2.5 min at 27,001 tables) + 1 min `s0` + ≈ 212 s writes + thrash + ≈ 2–4 min dump + ≈ 5 min scan ≈ 20–25 min each; D-C ≈ 20 min
→ ≈ 1.5 h for the four lifetimes. Nothing left running; the run folder trimmed at the end (distribution copy, templates, data,
commit logs, dumps deleted; logs, conf, harness, readings kept).
