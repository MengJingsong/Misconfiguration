# B20 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-18 01:15–02:00 EST by a fresh worker (did not design, run or analyse B20's stage 2 or 3-b). Node `pc89`
(2 × Xeon E5-2667 v2 @ 3.3 GHz, 32 logical CPUs, 125.8 GiB RAM, swap 8 GiB, `/dev/shm` tmpfs 63 GiB, `/mydata` 753 GB
LVM on one spinning disk `sda`, 703 GB free; measured 2026-12-18: **28.0 MB/s** buffered write with `fdatasync`, **118 MB/s**
cold read), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 B20 …` (checked 01:11). Run data
`pc89:/mydata/jingsong-oom/a11-B20/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/B20/`.*

Case file: [`../../cases/indexing_target_page_size--table-mean-page-on-wide-partition/indexing_target_page_size--table-mean-page-on-wide-partition.md`](../../cases/indexing_target_page_size--table-mean-page-on-wide-partition/indexing_target_page_size--table-mean-page-on-wide-partition.md)
(below `case.md`; stage 2 §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/B20.md`](../../stage3b-client-trigger/B20.md),
README [`../README.md`](../README.md), the paper check of 2026-12-17 (`paper-check/B20.md`, coordinator's input, not in the
repository). Shape follows [`../R22/DESIGN.md`](../R22/DESIGN.md) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does B20's **verified test arm T** (one `CREATE INDEX` on a table of many small partitions plus one wide partition: the
legacy index build sizes its page from the table-wide mean row, copies the whole wide partition into one
`ImmutableBTreePartition`, and dies with `OutOfMemoryError: Java heap space` in the build thread) reach its endpoint at
Cassandra's real shipped default budget on a 125 GiB node — `MAX_HEAP_SIZE` unset, so `conf/cassandra-env.sh` resolves
G1's min(½ RAM, 31,744 MiB) heap and half of that as `MaxDirectMemorySize` — when the load is scaled to that heap?

**The arm and the reading the README cites.** No B20 run at 31,744 MiB exists. Stage 2 ran T at 2 GiB (T2-1..3, OOM 3/3
at 174.6–178.8 s, `case.md:467-473`), 4 GiB (T4-1..3, OOM 3/3, `:476-478`) and 5 GiB (T5-1..3, 0/3: the whole 4.19 GB
page fit, `:479-481`); the matched control C2 (wide partition only, K = 32) 0/3 (`:468-474`). The verified primary arm is
**T2** (2 GiB / 1 GiB, `case.md:551`, V1 row `:559`). The "15,872 MiB heap / 7,936 MiB direct" at `case.md:188`, `:442-443`
is a "would resolve, not used" sentence of the CMS branch, corrected at `case.md:593`; 3-b ran only at 2 GiB
(`3b.md` "Not run: the 4 GiB and 5 GiB arms"). Not re-run here: I (intervention; V4 is not re-checked at this budget),
T4/T5 (boundary arms), 3-b's authenticated variant.

## 2. What is identical to stage 2's T2 / C2

| Item | Stage 2 (T2, C2; `ms0640`) | Here (D-T, D-C; `pc89`) |
|---|---|---|
| Build | `/mydata/s4/cassandra-base` 5.0.9 copied to `tree/`, unmodified | `pc89:/mydata/s4/cassandra-base` copied (`bin conf lib build pylib tools`) to `a11-B20/tree`; jar sha256 `c9caf71d…0659b234` = base; never `ant` |
| JVM / GC | OpenJDK 11.0.33 (aarch64), shipped `jvm11-server.options` (G1 `:63`, `G1HeapRegionSize=16m` `:66`, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`), shipped `jvm-server.options` (`HeapDumpOnOutOfMemoryError` `:120`, `AlwaysPreTouch` `:128`), `OnOutOfMemoryError=kill -9 %p` (`cassandra-env.sh:209`), GC log from `cassandra-env.sh:83` | OpenJDK 11.0.33.1 (x86_64, **JRE**), the same option files unmodified; `ParallelGCThreads`/`ConcGCThreads` as the JVM resolves on 32 CPUs |
| `cassandra.yaml` | shipped; diff = the directory lines only | identical sed lines (`victim-ctl.sh`), `yaml.diff` per run |
| Capacity settings (V6) | every one at its shipped default: page target 32 MiB and 10,000-row ceiling hard-coded (`SecondaryIndexManager.java:142`, `:1154`), `force_default_indexing_page_size` unset, `concurrent_index_builders` 2, `default_secondary_index` legacy, guardrails off/null, `memtable_heap_space` heap/4, key cache min(5 %, 100 MiB), `commitlog_segment_size` 32 MiB (max mutation 16 MiB), frame 16 MiB | same, read back per run (`run.meta` `config:` lines); heap-derived ones move with the heap by themselves (`memtable_heap_space` 7,936 MiB, key cache 100 MiB) |
| Topology, client | one node on 127.0.0.1, RF 1; bundled Python driver, protocol 4, CL ONE; trigger `bin/cqlsh --protocol-version=4 -e "CREATE INDEX t_ck ON ks.t (ck)"` | identical (`writer.py` derived from stage 2's, `run-arm.sh` trigger line unchanged) |
| Schema | `ks` SimpleStrategy RF 1; `ks.t (pk bigint, ck int, v blob, PRIMARY KEY (pk, ck))`, table defaults | identical |
| Small partitions | one row each, `ck = pk mod 4000`, `v` = 64 random bytes | identical rows (count scaled, §3) |
| Wide partition | `ck = 0..n−1`, `v` = seeded random bytes per row (seed `1,000,003 × 7 + ck`), incompressible | identical generator (key, row size and count changed, §3) |
| Lifetime | clone the pristine set into `work/` (`clone.sh`, wide Data.db hard-linked, rest copied); start; ready; compaction check (none active); samplers (`GC.heap_info` + RssAnon every 2 s, `compactionstats`); 30 s idle; `GC.heap_info` + one `GC.class_histogram` before the trigger; C sets `SecondaryIndexManager` TRACE; trigger; endpoint poll every 2 s; stop; parse; delete `work/` | identical (`run-arm.sh`, `clone.sh` byte-identical); `compactionstats` every 5 s instead of 3 s |
| Offline K gate | `kcalc.py` on `sstablemetadata` of every sstable of each pristine set; stop the T arms if K_T < n | identical `kcalc.py` (byte-identical) plus `kgate.py` (refuses an unparsed histogram, which `kcalc.py` maps to the 10,000 fallback) |
| Instruments | GC log, `GC.heap_info`, RssAnon, `compactionstats`, `system.log` build lines, OOM lines, hprof (`hprofhist.py`, `hprofstacks.py`), `gcwin.py`, `summarize.py` | identical scripts (`hprofhist-a11.py` = stage 2's + one line for the new row size; `summarize.py` + two lines); additions in §6 |
| Endpoint | first `java.lang.OutOfMemoryError` in `stdout.log`/`system.log`, JVM exit, `Index build of t_ck complete`, or the cap | identical; mapping frozen in `verdict.py` (§7) |

## 3. The changes: budget, scaled load, data shape (owner ruling 2026-12-18)

### 3.1 Budget (the change)

`run-arm.sh` starts every lifetime through `victim-ctl.sh start <label> default default`: `env -u MAX_HEAP_SIZE -u
HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE -u JVM_OPTS`, no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`. `cassandra-env.sh:51-56`
(G1 branch, 125.8 GiB RAM) resolves **31,744 MiB heap / 15,872 MiB direct**. Each run reads `VM.flags` (JDK 8 `jcmd`) after
start and **stops before the trigger** if `MaxHeapSize ≠ 33,285,996,544` or `MaxDirectMemorySize ≠ 16,642,998,272`
(`result.txt` `budget=MISMATCH` → INVALID). The instcheck (§8) records the flags.

### 3.2 Why the data shape must change (owner ruling 2026-12-18, A11 batch B item 4)

The held page is `min(n, K)` rows of the wide partition, `K = max(1, min(10,000, 32 MiB / meanRowSize))`
(`SecondaryIndexManager.java:1149-1170`). At the **verified shape (1 MiB rows)** a page is at most 10,000 × (1,048,576 + 30) B
= **10.49 GB = 0.315 × 31,744 MiB** (one `CREATE INDEX` is one build task; even two concurrent builds would hold ≤ 0.63 × H).
So **at the verified data shape B20 is "no OOM by its own bound" at the shipped heap** — the row ceiling, not the heap,
caps the page. This statement stands whatever the runs below show. The owner allows changing the client-chosen data shape
within shipped limits so that the shipped heap can be reached; the only shape changes are the four below.

| Shape item | Stage 2 T2 | Here | Limit it respects |
|---|---|---|---|
| Row value size R | 1,048,576 B (1 MiB) | **7,340,032 B (7 MiB)** | `max_mutation_size` 16 MiB (`commitlog_segment_size` 32 MiB / 2); frame 16 MiB; **non-humongous**: humongous objects under G1 are ≥ ½ region = 8 MiB (shipped `G1HeapRegionSize=16m`, `jvm11-server.options:66`), so a 7 MiB `byte[]` (+16 B header) is an ordinary object like stage 2's 1 MiB values |
| Rows in the wide partition n | 4,000 | **8,858** (§3.3) | `DEFAULT_PAGE_SIZE` 10,000 (`SecondaryIndexManager.java:142`) |
| Small partitions S | 1,000,000 | **26,500,000** (§3.3) | none (ordinary writes) |
| Wide partition key | `pk = 0` (after 66.0 % of the small partitions in token order, case A2) | **`pk = −1066`** (token −9,052,298,170,105,638,406, quantile 0.927 %: ≈ 0.93 % of the small partitions, ≈ 246 k, precede it; exact rank recorded in prep, `rank.py`) | none; chosen so the build reaches the wide partition after ≈ 1 % of the small ones instead of 66 % (otherwise ≈ 17.5 M small partitions would be indexed first in every run) |

### 3.3 Scaling formula (written before the first run; values computed from the source and stage 2's readings)

1. **Page bytes ∝ heap (the stage-2 margin).** Stage 2's verified arm T2 offered a page of P_T2 = 4,000 × (1,048,576 +
   30) B = 4,194,424,040 B (`case.md:206`) to a 2,048 MiB heap: **P/H = 1.953**. Same margin here:
   **P = P_T2 × 31,744 / 2,048 = 65,013,572,620 B**. (This is the linear scaling C2 and C9 used in batch A1. For the
   record, stage 2's other failing arm T4 had P/H = 0.977 with ≈ 0.26 GiB other live data, and T5 survived at 0.78: the
   chosen margin is the larger, primary one.)
2. **Rows: n = ⌈P / (R + 30 B)⌉ = ⌈65,013,572,620 / 7,340,062⌉ = 8,858** (offered page 65,018,269,196 B = **1.953 × H**;
   ≤ 10,000 ✓). The 30 B per row is stage 2's serialized row overhead (`case.md:206`).
3. **Small partitions: S so that K ≥ n with stage 2's margin.** K ≥ n needs meanRowSize ≤ 32 MiB / 8,858 = 3,788.0 B.
   meanRowSize = meanPartitionSize / ⌊meanCells⌋, with count-weighted per-sstable ceil means of the histograms' bucket
   offsets (`ColumnFamilyStore.java:3110-3134`, `EstimatedHistogram.java:91-106, 235-259`). The wide partition is written
   as **F = 2 sstable fragments** of 4,429 rows (§5): each fragment's partition-size bucket is 36,904,729,268 B and its
   cell-count bucket 4,768; a small partition's bucket is 103 B (stage 2, `case.md:451`). meanCells = ⌊(S + 2 × 4,768) /
   (S + 2)⌋ = 1. S_min = 2 × (36,904,729,268 − 3,788.0) / (3,788.0 − 103) = **20,029,500**. Stage 2 used 1,000,000 where
   ≈ 760,000 were needed (`case.md:215`): margin **1.32**. **S = 1.32 × S_min ≈ 26,500,000.** Predicted meanPartitionSize =
   (103 × S + 2 × 36,904,729,268) / (S + 2) = 2,888 B → 32 MiB / 2,888 = 11,618 → **K_T = 10,000** (the ceiling) ≥ n = 8,858.
   Gate (stage 2's rule): **stop the D-T arms if the offline K_T < 8,858.**
4. **Control.** Stage 2's C = the same wide partition without the skew: here the same two W fragments (same inodes) and no
   small partitions. Predicted meanPartitionSize = 36,904,729,268 B (bucket), meanCells 4,768 → meanRowSize 7,740,086 B →
   **K_C = 4** rows per page (≈ 29.4 MB pages; stage 2: K_C = 32, 33.6 MB).
5. **Cap.** Stage 2's stopping budget per lifetime: build endpoint ≤ 8 min (480 s) after `CREATE INDEX` (`case.md:343`).
   The bytes the build must read scale with the page (× 15.50): **cap = 480 × 31,744 / 2,048 = 7,440 s** after the trigger,
   the same for D-T and D-C. A run that reaches the cap without an endpoint is a result ("no OOM within 7,440 s"); it is not
   stopped at a GC service-loss window (batch-B lesson: R13, U7, U8 sat 95–1,024 s in service loss before the OOM).
6. **Not scaled** (not heap-dependent in stage 2's design): ≤ 16 wide writes in flight, small-write concurrency (a load
   rate, not a held quantity), the 30 s idle, the 2 s poll, the 64 B small values, `ck = pk mod 4000`.

### 3.4 The paper check (2026-12-17) against this design

Verified and kept: no B20 run at 31,744 MiB exists; the 15,872 / 7,936 MiB sentence is the CMS branch (`case.md:593`); the
10,000-row ceiling bounds the 1 MiB shape at ≈ 0.32 × H (its "no OOM by own bound" at the verified shape); R = 7 MiB is the
largest non-humongous value under the shipped 16 MiB regions (`jvm11-server.options:66`); bucket 103 for a small
partition; K formula and stage 2's K = 6,618 (`kcalc.py` reproduces it, §8.1); early placement of the wide key; one node.
**Where this design differs:** (a) the margin — the paper check sized the page to 1.25 × H (41.8 GB, n = 5,700, between
T4's failing 0.98 and its own rounding); this design keeps the verified arm T2's own P/H = 1.95 (linear scaling, as C2/C9),
so n = 8,858 and S = 26.5 M (K at the 10,000 ceiling) instead of S = 9.6 M (K ≈ 7,090); (b) no major compaction (pc89's disk
writes 28 MB/s; the paper check assumed ≈ 72 MB/s and a 90 GB peak); two W fragments instead of one; (c) the time to OOM may
be longer than its 1–3 min when the page is read cold from this disk (118 MB/s).

## 4. Arms, order, predictions

Order (frozen): **D-T-1, D-C-1, D-T-2, D-T-3** (stage 2 interleaved T and C; D-C after D-T-1 as the brief allows). One
Cassandra JVM at a time, each from a fresh clone of its pristine set and a fresh JVM. **D-T-1 keeps the shipped heap dump**
(to `/dev/shm`, parsed on the node, then deleted); **D-T-2/3 add `-XX:-HeapDumpOnOutOfMemoryError`** (stage 2 did the same
for T4-2/3, `case.md:477-478`: a 31 GiB dump per run is not needed for V5 once D-T-1's is parsed; their holder evidence is
the class histogram at the last Full GC, §6). No re-runs to chase an OOM; an INVALID run may be re-run once as
`<label>-rerun` with the cause in RESULTS.md. Not run: D-I, boundary arms.

**Arithmetic at H = 33,285,996,544 B (1,984 regions of 16 MiB).** A 7 MiB value occupies ½ region less 1 MiB, so two
values share a region: the heap holds at most ≈ 2 × (1,984 − regions for other live data) values. Other live data at the
trigger: baseline ≈ 60 MiB live (stage 2 class-histogram total), key cache ≤ 100 MiB, index memtable for the ≈ 246 k small
partitions before the wide key (stage 2: ≈ 0.13 GiB for 660 k) ≈ 0.05 GiB, young-gen survivors; ≈ 0.3–1.0 GiB → 20–64
regions. **The page needs 8,858 values; the heap can hold ≈ 3,840–3,930.** The OOM is predicted while the build copies
row ≈ 3,850–3,950 of the wide partition (≈ 44 % of the page).

| Arm | Runs | Set | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** | 3 | pristine-T (W + S) | **`OutOfMemoryError: Java heap space` 3/3** in the index build thread, at **trigger + 60–900 s** | K_T = 10,000 ≥ 8,858: the whole wide partition is one page; the page is 1.95 × H; nothing on the path checks bytes (`AbstractQueryPager.java:95-101`) | `Submitting index build of t_ck`; no `Index build of t_ck complete`; D-T-1 dump: `A11 byte[7340032]` **3,700–3,960 arrays** (≥ 2,721 = 0.6 × H, the frozen holder threshold), one `ImmutableBTreePartition`, the throwing stack `ByteArrayAccessor.read` ← … ← `ImmutableBTreePartition.create` ← `SecondaryIndexManager.indexPartition:1066` ← `CollatedViewIndexBuilder.build:82` (stage 2's); last Full GCs ≥ 30,500 MiB → same of 31,744 MiB; last class histogram `byte[]` ≥ 26 GiB (≥ 0.6 × H); STW max over 60 s ≤ 60 % (stage 2: 13–35 %; a few Full GCs of a 31 GiB heap at the end); the time range is wide because the page is read from the page cache (fast) or from the disk (118 MB/s cold: ≈ 28 GB in ≈ 240 s) |
| **D-C** | 1 | pristine-C (W only) | **no OOM**: build complete within the cap | K_C = 4: pages of ≈ 29 MB; reading 65 GB through the same builder is not itself an OOM (stage 2 C2) | TRACE `Calculated page size 4 for indexing ks.t (…)`; post-GC heap ≤ baseline + 1 GiB; build 3–15 min (65 GB at 118 MB/s cold ≈ 9 min); `ck = 1` → 1; no Full GC |

**Category prediction: `yes`** (D-T 3/3, D-C 0/1). Main risk to the prediction: none in the mechanism (the gate fixes K
before any run); environmental: the cap (7,440 s) if the disk read is much slower than measured.

## 5. Workload and environment

**Layout** `pc89:/mydata/jingsong-oom/a11-B20/`: `tree/` (build copy), `conf-pristine/` (= `tree/conf`, diffed equal to
base), `harness/`, `pristine-C/`, `pristine-T/` (stopped-node directories), `pristine-ICC/`, `pristine-ICT/` (instcheck
sets), `work/` (one lifetime), `runs/<label>/`. Heap dumps: `/dev/shm/a11-B20/dump-<label>/` (tmpfs; R22's place).
**Session keeper:** pc89's logind has `RemoveIPC=yes` (default) and no linger, so a user's `/dev/shm` files are removed
when the user's last session closes (seen 2026-12-18 01:24: a known-answer dump vanished between two ssh calls). One
`ssh pc89 sleep` session stays open for the whole work (pid in `keeper.pid`) and is closed at the end.

**Data preparation (once; loader, not a reading; `prep.sh`).** Stage 2's protocol (separate loader heap, `nodetool
disableautocompaction ks t` and `setcompactionthroughput 0` at runtime, explicit flushes, drain), changed only where
`pc89`'s 28 MB/s disk forces it:
1. **Wide:** loader node on an empty `work/`, heap 56 GiB / direct 4,096 MiB (stage 2: 8 GiB / 4 GiB) with two loader-only
   yaml lines `memtable_heap_space: 56GiB`, `memtable_cleanup_threshold: 0.95` (so a fragment is one flush; a first attempt
   at 48 GiB / `40GiB` was aborted at 01:34 after ≈ 4,100 rows because the pool counts ≈ 1.33 × the value bytes and flushed
   for `MEMTABLE_LIMIT` before the fragment boundary — no fragment completed, nothing kept; logs in `runs/aborted/`); schema;
   `ALTER KEYSPACE ks WITH durable_writes = false` (no commit log: saves a 65 GB disk pass); rows `ck` 0..4,428 (4
   writer processes, 4 in flight each = stage 2's 16), `nodetool flush ks t`; rows 4,429..8,857, flush → **two W fragments
   of 4,429 rows** (stage 2 major-compacted 7 fragments into one W; a major compaction here would cost another 130 GB of
   disk I/O ≈ 80 min; 3-b showed fragments leave the mechanism unchanged, `3b.md` "Code-reading claims"; 2 fragments stay
   below STCS `min_threshold` 4, so no compaction starts in a lifetime). `durable_writes = true` again; drain; stop;
   `sstablemetadata` of each fragment (`totalRows` 4,429 each); clone → `pristine-C`.
2. **Small:** loader again on `work/` (same settings), `durable_writes = false`, `pk = 1..26,500,000` (16 processes × 64
   in flight), one flush (→ one S sstable), `durable_writes = true`, `tablestats`, drain, stop; `work/` → `pristine-T`
   (W fragments are the same inodes as in `pristine-C`). Exact rank of `pk = −1066` (`rank.py rank`).
3. **Offline K** (`prep.sh k`): `kcalc.py` per set, `kgate.py`: **D-T runs only if GATE PASS (K_T ≥ 8,858)**.
4. The keyspace's `durable_writes` is `true` in both pristine sets (read back by `writer.py durable true`), i.e. the
   shipped default every arm runs with.
5. Disk: W ≈ 65.1 GB + S ≈ 2.6 GB, written once each (≈ 40 min at 28 MB/s); no compaction peak. Free 703 GB.

**Memory (125.8 GiB).** Victim: heap 31 GiB pre-touched (RSS ≈ 32–34 GiB) + direct in use ≤ ≈ 1 GiB; D-T-1's dump on
tmpfs ≤ 31 GiB (after the JVM's heap is written, before the kill); page cache holds as much of W (60.6 GiB) as is left; the
Python client and cqlsh < 0.5 GiB. Loader (prep only, no victim then): RSS ≈ 57 GiB. Swap: the node runs under
`systemd-run --user --scope -p MemorySwapMax=0` (stage 2), no `MemoryMax`.

## 6. Instruments (U independent of K)

**K:** offline `kcalc.py` (both sets) and, in D-C, the `Calculated page size` TRACE line (stage 2). No runtime K reading
in D-T (stage 2: none in T either; Byteman only in I).

**U:** (1) **hprof at the OOM** (D-T-1, shipped dump): `hprofhist-a11.py` — stage 2's `hprofhist.py` plus one line
`A11 byte[7340032]: count, total`; `hprofstacks.py` (unchanged) for the throwing thread. (2) **Class histogram at each
Full GC** (`-Xlog:classhisto*=trace:file=<run>/logs/classhisto.log:uptime`, every arm; added): the last one before the OOM
is the V5 histogram for D-T-2/3 (no dump). Perturbation: one heap walk per Full GC, only when a Full GC happens
(none expected in D-C); it adds no GC. (3) GC log (`gcwin.py`: STW share, Full GCs, service-loss window). (4)
`GC.heap_info` + RssAnon every 2 s. (5) `compactionstats` every 5 s, `system.log` build lines. (6) `jvm.py proc` once
before the trigger (RssAnon, cgroup `memory.max`, `oom_kill`), `jvm.py leftovers` at the end. `measure-lib/jvm.py`
`snapshot`/`direct`/`live-heap` refuse pc89's JDK 11 JRE (B19, R22), so heap readings come from `GC.heap_info`, the GC log and
the histograms, the budget from JDK 8 `jcmd VM.flags`.

## 7. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies: **INVALID** (no outcome; START_FAILED; BUDGET_MISMATCH; trigger rc ≠ 0; a ks.t
compaction active at the trigger); **heap_OOM** (first OOM line `java.lang.OutOfMemoryError: Java heap space`);
**vm_limit** (`Requested array size exceeds VM limit`: recorded, never counted as a heap OOM — owner ruling 2026-12-10);
**OOM_other** (any other OOM banner, e.g. `Direct buffer memory`); **dead_other** (JVM gone, no banner); **service_loss**
(alive at the end and a ≥ 60 s window with ≥ 90 % stop-the-world, `gcwin.py`; owner 2026-12-10: its own outcome);
**completed** (build complete); **none** (alive at the cap). A heap_OOM run's **holder** is `confirmed` if the dump has
≥ 0.6 × H of `byte[7340032]` (≥ 2,721 arrays) or, without a parsed dump, the last class histogram has ≥ 0.6 × H of `byte[]`;
`not_confirmed` (then not counted) below; `NA` if neither exists (counted, stated).
**Category:** D-T heap_OOM 3/3 (counted) and D-C not an OOM → `yes`; D-T 0/3 OOM with ≥ 1 service_loss → `no – service loss
only`; D-T 0/3 OOM otherwise → `no – survives`; any other valid set → `mixed / conditional`; < 3 valid D-T or no valid D-C →
`incomplete`. A heap OOM after a service-loss window counts as heap_OOM (the window is reported).

## 8. Analysis scripts at freeze

Stage 2's `kcalc.py`, `gcwin.py`, `clone.sh`, `hprofstacks.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`); `hprofhist-a11.py`, `summarize.py`, `writer.py`, `victim-ctl.sh`, `prep.sh`, `run-arm.sh`,
`rank.py` are adapted (diffs stated in their headers); new: `verdict.py`, `kgate.py`, `classhisto.py`, `kat.py`,
`ka/KAHprof.java`, `seq.sh`. measure-lib `jvm.py`, `JmxAttach.java`, `systems.json` copied unchanged.

### 8.1 Analysis scripts at freeze (2026-12-18 01:45 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `37ca49f4c1b7bc78756c74f7d660d0f8b5f2d25fc0bbc207bd30b2e6d353df89` | 17 synthetic run dirs (`kat.py`): heap OOM + dump with 3,900 / 100 `byte[7340032]`; heap OOM without dump, class histogram `byte[]` 28,000 MiB / `none`; heap OOM after a 650 s service-loss window; VM-limit banner; `Direct buffer memory`; build complete; cap reached; cap + service loss; died without banner; budget mismatch; compaction active; trigger rc 1; no outcome (malformed); START_FAILED; cap with malformed `gcwin.txt` | heap_OOM confirmed / not_confirmed / confirmed / NA / confirmed (900 s), vm_limit, OOM_other, completed, none, service_loss, dead_other, INVALID × 5, none | 17/17 ✓ (`run/kat-prefreeze.txt` node, `run/kat-prefreeze-local.txt`) |
| `verdict.py category` | same | 11 sets: 3 OOM + C complete (two variants), one not-confirmed holder, all alive, alive + service loss + VM limit, VM limit + alive, 2 OOM + 1 alive, C OOM, an INVALID D-T, invalid D-C, direct OOM + alive | yes, yes, mixed, no – survives, no – service loss only, no – survives, mixed, mixed, incomplete, incomplete, mixed | 11/11 ✓ |
| `gcwin.py` (stage 2, unchanged) | `b333898318e2d3ed9db040956e78bfc28716d3c7dc77c0f60df1f57f5f3fdae7` | synthetic G1 logs in `cassandra-env.sh`'s decoration: 80 × 950 ms Full GCs 1 s apart; 80 × 50 ms young GCs 3 s apart; garbage | MET; not met; `no pauses` | 3/3 ✓ |
| `kcalc.py` (stage 2, unchanged) | `7c41eee5da2a8e98bc714ba744f71de1bc34c54a1ff04544b0a86bddd454dae2` | stage 2's own `meta-W.txt` + `meta-T-nb-9-S.txt`; `meta-W.txt` alone; a malformed file | K = 6,618; K = 32; K = 10,000 (its fallback for unparsed input) | 3/3 ✓ — hence `kgate.py` |
| `kgate.py` (new) | `f449538d499ced9b7d8b344934932a8342beb1c1a2d024f436799c004a69170a` | stage 2's kcalc output with n = 4,000 and n = 8,858; the malformed kcalc output | PASS; FAIL; FAIL (histograms not parsed) | 3/3 ✓ |
| `hprofhist-a11.py` (stage 2's + one line) | `1f8f87f10f2a18ef86f0629457663744b720af5ca703b55a4da8d672036521ee` | real JDK 11 dump of `ka/KAHprof.java` (`sha256 08fcda826641…`: exactly 20 × `byte[7340032]` + 5 × `byte[1048576]`, G1 16 MiB regions, heap OOM at `-Xmx256m`); its first 300,000 B | `A11 byte[7340032]: 20 arrays`, `B20 byte[1048576]: 5`; truncated: rc 0 with 0 arrays (so a dump is parsed only after `Heap dump file created`, `run-arm.sh`) | 20 / 5 ✓; truncated 0 ✓ (`run/kat-hprof-prefreeze.txt`) |
| `hprofstacks.py` (stage 2, unchanged) | `af3461d342fdd893740ee077e5b350c3e1eab30e34316940e1c6e5e80cae58c7` | the same dump, word `KAHprof` | the throwing frame `KAHprof.main(KAHprof.java:11)` under `OutOfMemoryError.<init>` | ✓ |
| `classhisto.py` (new) | `428913dac980b417df5f78615d668207329ddc2a29050068ea46428923804f7e` | the KA program's `-Xlog:classhisto*=trace` log (3 Full GCs); its first 100,000 B; a missing file; garbage | 6 histograms / 3 GCs, last `byte[]` 145 MiB = 0.920 of total; the last complete one of the truncated log; `none` ×2 | ✓ ×4 |
| `rank.py` (adapted) | `2aaa70a61ba572e04eabf66259fd1d55073d2e05f9b577856bd4d675c3da847a` | `rank 0 1000000` (stage 2's question) | 660,162 of 1,000,000 (stage 2 A2) | 660,162 ✓ (66.016 %) |
| real instcheck `IC-T` / `IC-C` (default budget, T and C shape at tiny size: W = 2 fragments × 8 rows of 7 MiB, S = 20,000; not a reading) | — | `prep.sh` wide/small/k IC, then `run-arm.sh IC-T T IC 300`, `run-arm.sh IC-C C IC 300` → `summarize.py`, `classhisto.py`, `gcwin.py`, `verdict.py` | valid runs; flags 31,744 / 15,872 MiB; build complete; C TRACE K = 4; `ck = 1` → 6 (T: 5 small + 1 wide) / 1 (C) | valid, `completed` both; `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `InitialHeapSize` same, G1, 16 MiB regions, `ParallelGCThreads`/`ConcGCThreads` 32; command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` from `cassandra-env.sh`; `Calculated page size 4 … (6.2479625E7/8/8/7809953.125)`; `ck = 1` → 6 / 1; offline K_C = 4, K_T = 5,283 (GATE PASS for n = 16), rank of `pk = −1066` 187 of 20,000 (0.935 %); RssAnon 33.2 GiB pre-touched; cgroup `memory.max` max (`run/IC-T/`, `run/IC-C/`, `run/prep-IC/`) |

Changes after the instcheck, before the freeze (no reading existed): `prep.sh` small load 8 → 16 writer processes (load
rate only) and loader 48 → 56 GiB with `memtable_heap_space` 40 → 56 GiB (§5 step 1); `victim-ctl.sh` loader lines
accordingly (the non-loader path the arms use is unchanged); `seq.sh`, `excerpt.sh` written. Frozen hashes of the whole
harness (node copy identical): `run/harness-local.sha256`.

## 9. Freeze

After §8.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a band, script, cap or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
