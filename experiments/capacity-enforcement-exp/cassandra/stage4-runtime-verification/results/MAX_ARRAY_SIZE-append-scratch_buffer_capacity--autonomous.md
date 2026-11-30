# MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous — stage-4 results  <!-- file: results/MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous.md; written outside the repo at ~/writeup-ext/out/o169/results.md -->

> **Case:** `MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous` (stage-3 order 169, extension set, band B; filed case file `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/MAX_ARRAY_SIZE-append-scratch_buffer_capacity--autonomous.md`; the amended copy is `~/writeup-ext/out/o169/case-amended.md`, outside the repo)
>
> **Status:** verdict filed (2026-11-29 MST / 2026-11-30 UTC). Run 1 is done at both tiers and self-checked. There is no run 2.
>
> **Outcome class:** **true positive** (estimate `positive`, effect `caps`; unit and cluster tiers both Confirmed). See the [definition](../../../stage4-runtime-verification/README.md#outcome-class).
>
> **Agent:** autonomous (the suffix of the case-file stem). Below, "§9a" means each tier's predictions and readings table: B2f/B2g for the unit tier and B3f/B3g for the cluster tier. "§9b–§9e" means B2a–B2e or B3a–B3e. The case file's feedback section is section D. The run was done as Jingsong by a fresh stage-4 agent on 2026-11-29 (MST; 2026-11-30 UTC). The earlier draft in `~/writeup-ext/out/o169/MAX_ARRAY_SIZE-…--autonomous.md` (2026-11-24) is byte-identical to the filed file and was not otherwise used; no earlier stage-4 attempt left a run folder on the node.

## 1. Before run 1: design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed at repo commit `fbf13e8c0`; repo HEAD at the audit `28362d1b1`. sha256 as filed: `359ea0631124866b3b88ec0e72666635cda6089096a2c2e97b761e035898a92e` (matches `_INDEX.md` §4). **The audit added 15 dated amendment notes (2026-11-29) before any reading. sha256 after them, frozen at 2026-11-30T02:10:49Z, before the build finished and before any harness run (first run 02:16:26Z): `5f98e5c3c7204b6ba502eefaad3ed1e5c56973094ae59ebadd6d4995e9d2ee78`** (`run1/frozen-sha256.txt`). For the hash with section D filled, see §8. |
| **Harness** | `~/writeup-ext/out/o169/harness/`, not committed: `org/apache/cassandra/io/util/ScratchCapProbe.java` `0e844280…` (U1, B2c), `S3RowWriterProbe.java` `6d5caad4…` (U2, B2c with the key amendment), `unit.sh` `dbe52e24…` (B2e order), `DirectPoller.java` `e5e446a4…` (20 ms JMX poller, B3d amendment), `writer.py` `d827fc0f…` (B3c writer, bundled driver 3.29.0), `cluster.sh` `0740fcf9…` (B3a config + B3e steps), `summarize_cluster.py` `9dbba4bd…` (trace summary). Both probes sample the direct pool every 10 ms (B2a) and record every change > 1 MiB as a `LEVEL` line. |
| **Instrument checks** | **U1 known answer** (`run1/unit/check-u1-8MiB.out`): 8 × 1 MiB aligned writes → capacities 128 → 1,048,576 → 2,097,152 → 4,194,304 → 8,388,608, no throw, peak direct 12,582,912 (= 4 MiB + 8 MiB during the last copy), 128 after `close()`: exact. **U2 known answer** (`run1/unit/check-u2-N3.out`, `.ls`): N = 3 → `RESULT ok`, `oa-2-big-Data.db` 3,145,791 B (3 × 1 MiB + 63), direct back to 57 KB. **Poller** cross-check: at each cluster baseline the 20 ms poller and one `nodetool sjk mx` read agree exactly (640,350,657 / 2,049,741,651 / 2,410,477,218 B; `run1/cluster/R*/sjk-baseline.txt` vs `direct.csv`). The node JVM had `-Xmx12G -XX:MaxDirectMemorySize=8G -XX:+UseG1GC` (`R*/jvm-flags.txt`). |
| **Tiers and values** | **Unit (B2):** U1 = 1,400 / 2,047 / 2,100 MiB of aligned 1 MiB writes to the scratch buffer; U2 = one row of N = 1,400 / 2,046 / 2,049 / 2,240 map entries of 1 MiB through `CQLSSTableWriter` → `SortedTableWriter.append`; controls c1 (`DOB_DOUBLING_THRESHOLD_MB=4096`, U2 2,240 and U1 2,100), c2 (`dob.allocate_type=ONHEAP`, `-Xmx12g`, U2 2,240), c3 (`-XX:MaxDirectMemorySize=3g`, U2 2,240). 11 JVMs. **Cluster (B3):** one node, major compaction of one row of E = 560 (R1), 1,904 (R2), 2,240 (R3) entries spread over 8 SSTables; fresh data and a node restart per run. |
| **Audit bottom line** | **Ready after amendments** (2026-11-29) |

### 1.1 Design audit

Estimate: **positive**. `MAX_ARRAY_SIZE` (`Integer.MAX_VALUE − 8`) is a hard-coded constant; the claim is that it caps the per-thread row-serialization scratch buffer (direct memory) and makes `SortedTableWriter.append` fail with `PartitionSerializationException` (cause `BufferOverflowException`) for a row body above it.

Citations spot-checked against the pinned source (`systems/cassandra/source/`, `cassandra-5.0.9`, `git status` clean):
- `DataOutputBuffer.java:48,53-55,63-92` (scratch buffer, recycle rule, `DIRECT` default), `:118` (the constant), `:121-125`, `:136-139`, `:149-155` (the check), `:158-172`, `:174-188` (`expandToFit`, `setBuffer` frees the old buffer)
- `BufferedDataOutputStreamPlus.java:100-114` (`write(byte[])`), `:127-138` (`write(ByteBuffer)`: fill the remainder, then `doFlush(remaining)`)
- `UnfilteredSerializer.java:193-204` (SSTable rows go through the scratch buffer in a try-with-resources)
- `SortedTableWriter.java:132-160` (the given line `:155`), `PartitionSerializationException.java:25-36` (message format)
- `CassandraRelevantProperties.java:183,203,204`
- `CQLSSTableWriter.java:427-606` (`inDirectory`, `forTable`, `using`, `sorted`), `SSTableSimpleWriter.java:60-100` (the sorted writer keeps one `PartitionUpdate.Builder` per key and writes it on `close()`)
- `CompactionTask.java:177,222-233` (the rate limiter is acquired after each whole partition)
- `DatabaseDescriptor.java:895-901` (`max_mutation_size` = half the 32 MiB segment), `conf/cassandra.yaml:660,742,825,1230,1251`, `conf/cassandra-env.sh:111-158` (G1: `MAX_HEAP_SIZE` alone; `MAX_DIRECT_MEMORY_SIZE` honoured)

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: capacity in bytes of the scratch `DataOutputBuffer`, direct memory by default. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (operand sweep) | A1: the constant cannot be set without a rebuild. B2b/B3b sweep the operand across the cap (U1 three sizes, U2 four, cluster three) and add controls (c1 growth policy, c2 allocation type, c3 JVM direct limit). This is the `none`-type / constant design the README allows. |
| A. Core question | real resource measured, not only the counter | Met | B2d/B3d: the JVM's own direct pool `MemoryUsed` (and heap for c2, RSS at the cluster tier). The check has no counter; U1 also reads `capacity()` directly. Gap named in B2d/B3d: in U2 and the cluster the buffer capacity is inferred from direct-pool plateaus. |
| A. Core question | usage driven to the limit and past it | Met | U1 2,100 MiB, U2 N = 2,049/2,240 and R3 exceed 2,147,483,639 B; U1 2,047, U2 2,046 and R2 reach the saturated capacity without exceeding the body limit. |
| B. Logic | mapped "How this verifies" block | Met | Hypothesis B1; test B2b–e / B3b–e; prediction B2f / B3f; refuted-if = B2g rows 3–4, B3g rows 3–4. |
| B. Logic | prediction in numbers | Met | Exact throw position (2,147,483,639), boundary N 2,046 vs 2,049, exact capacity sequence, peaks in bytes. |
| B. Logic | every plausible outcome has a row | Partly → Met | Rows for confirmed, boundary, no cap (write succeeds), memory bound broken, another limit first, workload not reaching the operand, instrument wrong. **But the memory-bound rows used a 3.7e9 B threshold that the source itself contradicts for U2 and the cluster tier** (finding 1 below): applied as amendment 1. |
| B. Logic | confirmation needs ceiling and direct disallow evidence | Met | B2g/B3g row 1 needs the throw (BOE at `validateReallocation` through `append`, observed in the stack) and the capacity/plateau at the cap. |
| B. Logic | alternatives and their controls | Met | B2h/B3h: below-cap positive controls (U2 1,400; R1, R2), the 2,046/2,049 bracket, c1–c3, fresh JVM per run, chunk cache off, one compactor, autocompaction off, fresh data per run. |
| C. Specific | a human can follow it | Met | A3 step list and B1. |
| C. Specific | an AI can run it without re-deriving | Partly → Met | B2c did not say the map keys must be distinct across calls ("14 distinct keys" per call); a repeated key would overwrite cells and shrink the row. Clarified (amendment 3). |
| C. Specific | values, commands, observables exact | Partly → Met | B3d's 1 s `sjk mx` sampler cannot see the R3 plateau (finding 2): replaced by a 20 ms JMX poller on the same attribute (amendment 2). |
| D. Runnable | prerequisites exist or are listed | Met | `ms0625`: JDK 11.0.33, Ant 1.10.12, a built `/mydata/s4/cassandra-base` (without `src/`; see §2). Probes and the cluster scripts are step-1 work (B2a names them). |
| D. Runnable | workload arithmetic | Met | Unit: ≤ 3.9e9 B direct + ≤ 2.4 GB heap rows per JVM, 2.2 GB of disk; cluster: 12 GiB heap + 8 GiB direct cap, ≤ 7 GB of disk. Node: 62 GiB RAM (61 available), 27 GB free on `/mydata`, 8 cores. Commit-log segment 32 MiB → 16 MiB max mutation > 14 MiB updates. |
| D. Runnable | load-bearing citations spot-checked | Met | All match. Findings 1 and 2 come from the spot-check, not from any reading. |

**Finding 1 (source-derived, before any reading): the A3 growth sequence holds only for 1 MiB-aligned writes.** `BufferedDataOutputStreamPlus.write(ByteBuffer)` fills the remaining space and calls `doFlush(remaining)`, so `calculateNewSize` returns `max(2·cap, cap + remaining)`. In U1 the first 1 MiB chunk starts at position 0, giving 1,048,576 and then exact powers of two up to 64 MiB → 128 MiB → ×1.5 … 1,528,823,808 → 2,147,483,639 (A3's sequence, peak 3,676,307,447). In a row body the first cell value starts at an offset p0 of a few header bytes, so the first expansion gives 1,048,576 + p0; doubling reaches 64 MiB + 64·p0, which is already above the 64 MiB threshold, so ×1.5 starts one step earlier and the sequence ends … 1,146.6e6 → **1,719.94e6–1,720.03e6** (p0 = 8–64) → 2,147,483,639. The last-expansion peak is then **≈ 3.8674e9 B** (3.60 GiB), not 3.68e9; R1's buffer ends at ≈ 764.4e6 (peak ≈ 1.27e9) and U2 1,400's peak is ≈ 2.87e9. On any growth path the last pre-saturation capacity is below `MAX_ARRAY_SIZE`, so the peak is always < 2 × `MAX_ARRAY_SIZE` = 4.295e9. With the filed 3.7e9 threshold, B2g row 4 and B3g row 4 would have read "claim wrong" on a correct mechanism. (Simulated from the source formulas; `run1/` has no reading behind it.)

**Finding 2: the compaction rate limiter does not throttle inside one partition.** `CompactionTask` calls `compactionRateLimiterAcquire` after each `writer.append(partition)` (`:222-233`), so the single merged row is serialized at memory speed once its 8 source rows are read. B3c's "Compaction at 64 MiB/s … about 32 s" and B3d's "the plateau lasts several seconds (≈ 9 s), so 1 s sampling sees it" do not hold, and on an m400 each `nodetool sjk mx` call starts a JVM taking seconds.

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Correct the overshoot numbers for row bodies (A3, B1) and the predictions that depend on them (B2f U2 1,400 / 2,046 / 2,049+ / c2; B3f R1 / R2 / R3); move the memory-bound line of B2g/B3g rows 1 and 4 from 3.7e9 to **4.0e9 B** above baseline (between the source-derived 3.87e9 and the hard bound 4.295e9). | **Applied**, 11 dated notes next to the text (A3, B1, B2f ×4, B2g, B3f ×3, B3g ×2) | Finding 1: a source-derived arithmetic error; it does not depend on any reading. Claim direction, throw position, boundary and the other rows are unchanged. |
| 2 | B3d: sample direct `MemoryUsed` with one long-running JMX client every 20 ms (same MBean attribute), keep RSS at 1 s, take one `sjk mx` reading at baseline as a cross-check; B3c: note that compaction of the single row is not throttled. | **Applied**, dated notes next to B3c "Duration" and B3d | Finding 2: the filed instrument could miss the observable B3g row 1 needs. |
| 3 | B2c: the map keys are distinct across all calls (keys 0..N−1). | **Applied**, dated comment in the B2c code block | Needed for an unambiguous run. |
| 4 | Stage 3: when a design predicts a growth sequence, derive it from the actual write pattern (offset of the first expansion), not from the initial capacity alone. | Not applied (stage 3) | General method note. |
| 5 | B4/B2a paths `/local/s3u`, `/local/s3c` are mapped to `/mydata/jingsong-cass-s4/o169/{s3u,s3c}` per `environment.md`. | Environment mapping, recorded in §2 | Not a change to the case. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-30 UTC (2026-11-29 MST). Lock 02:06:52Z; freeze 02:10:49Z; build 02:11–02:14Z; instrument checks 02:16Z; unit tier 02:16:59–02:23:11Z; cluster R1 02:23:59–02:32:44Z, R2 02:32:44–02:42:51Z, R3 02:42:51–02:52:42Z; cleanup and lock released 02:53:33Z. |
| Node | `ms0625` = `node0.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, **aarch64** (Utah m400), 8 cores, 62 GiB RAM (61 GiB available), 8 GiB swap. Lock `/mydata/s4/NODE-LOCK` held throughout. |
| OS and kernel | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK | OpenJDK 11.0.33 (2026-10-20), arm64 |
| Ant | 1.10.12 |
| Local copy | `/mydata/jingsong-cass-s4/o169/src` = `cp -a /mydata/s4/cassandra-base` (built tree without `src/`), then the pinned `systems/cassandra/source/` (repo HEAD `28362d1b1`, `cassandra-5.0.9`, `git status` clean) rsync'd over it excluding `build/` and `.git` (`DataOutputBuffer.java` md5 `f4dedbe5…` on both sides), then `ant -Dno-checkstyle=true jar`: 3 min 23 s, `BUILD SUCCESSFUL` (`run1/build.log`). Nothing was built in the repository. |
| Case-file / harness commit | Case file outside the repo (sha256 in §1). Harness not committed. |
| Storage | `/dev/mapper/emulab-node0--bs` on `/mydata`, 39 GB, 27 GB free. Unit output `/mydata/jingsong-cass-s4/o169/s3u/out` (≤ 2.2 GB, deleted after each run); node data `/mydata/jingsong-cass-s4/o169/s3c/{data,commitlog,saved_caches,hints,cdc}` (wiped after each run). |
| Unit JVM | B2a: `-Xmx6g -XX:MaxDirectMemorySize=6g -Dcassandra.storagedir=…/s3u/storage`, plus `-Dcassandra.logdir` and the JDK 11 module flags of `conf/jvm11-clients.options` (no memory options); classpath B2a. c2 adds `-Xmx12g`, c3 `-XX:MaxDirectMemorySize=3g` (the later flag wins; the probes print the JVM arguments). |
| Node config | B3a: the five directories on local disk, `listen_address`/`rpc_address: 127.0.0.1`, `concurrent_compactors: 1`, `file_cache_enabled: false`; `compaction_throughput: 64MiB/s`, `commitlog_segment_size: 32MiB` and `memtable_allocation_type: heap_buffers` left at the shipped values (`run1/cluster/yaml.diff`, `R*/cassandra.yaml.used`). `commitlog_disk_access_mode` resolved to `mmap`. Start: `MAX_HEAP_SIZE=12G MAX_DIRECT_MEMORY_SIZE=8G bin/cassandra -p …/pid`. Ports 7000/7199/9042/9091 free before each start. |
| Full logs | `~/writeup-ext/out/o169/run1/` (3.1 MB): `unit/` (one `.out` per JVM, `.ls` listings, `commands.log`), `cluster/R1..R3/` (`commands.log`, `writer.log`, `direct.csv` 20 ms trace, `rss.csv`, `summary.txt`, `compact.out`, `tablestats-{before,after}.txt`, `ls-{before,after}.txt`, `system-grep.txt`, `system.log.gz`, `sjk-baseline.txt`, `jvm-flags.txt`), `build.log`, `frozen-sha256.txt`. The same logs and the harness remain on the node in `/mydata/jingsong-cass-s4/o169/` (3.1 MB). |

**Environment deviations (none changes B1):**
1. The copy is `cp -a` of the base plus an rsync of the pinned source, not a plain `rsync -a <source>/` (B2a/B3a), and the paths are `/mydata/jingsong-cass-s4/o169/{s3u,s3c}` instead of `/local/s3u`, `/local/s3c` (`environment.md`).
2. The node is aarch64. The mechanism is Java code; the readings are byte-exact to the source arithmetic.
3. The cluster tier ran with 12 GiB heap on a 62 GiB node (B3a asks ≥ 32 GiB RAM): met.
4. `cluster.sh` waited for a `pending tasks: 0` line that 5.0's `compactionstats` prints as `pending tasks   0`, so each run idled about 5.5 min after `nodetool compact` returned (the compaction itself is synchronous and had ended: `COMPACT_END`, and `compactionstats.txt` shows 0 pending). The poller kept sampling throughout; no reading is affected.

## 3. Runbook defects

None during run 1. Every step of B2e and B3e ran as written (with the audit amendments of §1). The harness wait-loop issue (§2 deviation 4) is in the harness, not the runbook.

## 4. Run 1

**Scope:** both tiers, every value. **Command logs:** `run1/unit/commands.log`, `run1/cluster/R*/commands.log`.

### 4.1 Readings

**Unit tier.** All values are bytes; "above" is above the probe's own baseline.

| Run | Result | Capacity / plateau sequence (tail) | Peak direct above baseline | After | Data.db | Evidence |
|---|---|---|---|---|---|---|
| U1 1,400 MiB | no throw, position 1,468,006,400 | … 1,019,215,872 → **1,528,823,808** | 2,548,039,680 | capacity 128, direct 128 | — | `unit/U1-1400.out` |
| U1 2,047 MiB | no throw, position 2,146,435,072 | … 1,528,823,808 → **2,147,483,639** | **3,676,307,447** | 128 / 128 | — | `unit/U1-2047.out` |
| U1 2,100 MiB | **`BufferOverflowException` at position 2,147,483,639**, capacity 2,147,483,639; top frame `DataOutputBuffer.validateReallocation(:153)` | same as 2,047 (capacity never above 2,147,483,639) | 3,676,307,447 | 128 / 128 | — | `unit/U1-2100.out` |
| c1 U1 2,100 MiB (threshold 4096) | BOE at position 2,147,483,639 | 128 → 1,048,576 → … → 536,870,912 → **1,073,741,824** → 2,147,483,639 (pure doubling) | **3,221,225,463** | 128 / 128 | — | `unit/c1-U1-2100.out` |
| U2 N = 1,400 | `RESULT ok` | `LEVEL` … 1,146,637,541 → **1,719.9e6** (shifted sequence) | **2,866,593,849** | +57,474 | 1,468,028,817 | `unit/U2-1400.out`, `.ls` |
| U2 N = 2,046 | `RESULT ok` | … 1,719,956,310 → **2,147,483,641** (held 12.5 s while Data.db is written) | **3,867,439,949** (= 1,719,956,310 + 2,147,483,639) | +57,474 | **2,145,419,249** | `unit/U2-2046.out`, `.ls` |
| U2 N = 2,049 | **`PartitionSerializationException: Failed to serialize partition key '1' on table 't' in keyspace 'ks'.`**, cause `BufferOverflowException`; stack `validateReallocation(:153)` ← `calculateNewSize` ← `expandToFit` ← … `UnfilteredSerializer.serialize` … ← `SortedTableWriter.append(:157)` ← `SimpleSSTableMultiWriter.append` ← `SSTableTxnWriter` ← `CQLSSTableWriter.close` | same tail | 3,867,439,949 | **+130** | **none** (`total 0`) | `unit/U2-2049.out`, `.ls` |
| U2 N = 2,240 | same PSE ← BOE, same stack | same tail | 3,867,439,949 | +130 | none | `unit/U2-2240.out`, `.ls` |
| c1 U2 2,240 (threshold 4096) | PSE ← BOE | … 1,073,760,258 → 2,147,483,641 | **3,221,243,897** | +130 | none | `unit/c1-U2-2240.out` |
| c2 U2 2,240 (`ONHEAP`, `-Xmx12g`) | PSE ← BOE | — (heap) | direct **+2** (flat); **heap +3,878,556,560** (3.61 GiB) | direct +0 | none | `unit/c2-U2-2240.out` |
| c3 U2 2,240 (`MaxDirectMemorySize=3g`) | **`OutOfMemoryError: Direct buffer memory`** in `ByteBuffer.allocateDirect` ← `DataOutputBuffer…allocate(:87)` ← `expandToFit(:178)`; no PSE in the output | … 2,866,593,849 transient → 1,719,956,310 → (allocation of 2,147,483,639 fails) | 2,866,593,849 | +128 | none | `unit/c3-U2-2240.out` |

**Cluster tier** (direct values above the median of the 4 s before `nodetool compact`; 20 ms poller).

| Run | Observable (B3d) | Reading | Evidence |
|---|---|---|---|
| R1 E = 560 (control) | writes | 40 updates of 14 × 1 MiB, 8 flushes, 8 SSTables, 587,285,518 B live; no mutation-size error | `R1/writer.log`, `tablestats-before.txt`, `system.log.gz` |
| | compaction | `nodetool compact` rc 0 in 14.3 s; 1 SSTable, 587,250,665 B | `R1/commands.log`, `tablestats-after.txt` |
| | direct | baseline 640,350,657; plateaus … 509.6e6+764.4e6 transient → **764,420,761** for 3.45 s; peak **1,274,034,529**; after −142,082 | `R1/summary.txt`, `direct.csv` |
| R2 E = 1,904 (below the cap) | writes | 136 updates, 8 flushes, 8 SSTables, 1,996,674,977 B | `R2/writer.log`, `tablestats-before.txt` |
| | compaction | rc 0 in 38.4 s; 1 SSTable, 1,996,640,284 B; no PSE/BOE in `system.log` | `R2/commands.log`, `tablestats-after.txt`, `system-grep.txt` |
| | direct | baseline 2,049,741,651; … 1,719,946,576 → transient **3,867,430,215** (1.71 s) → plateau **2,147,483,748 for 11.89 s**; after −143,120 | `R2/summary.txt` |
| R3 E = 2,240 (above the cap) | writes | 160 updates, 8 flushes, 8 SSTables, 2,349,022,324 B | `R3/writer.log`, `tablestats-before.txt` |
| | compaction | **rc 2** after 11.9 s, `error: null` / `java.nio.BufferOverflowException`; `system.log`: `ERROR [CompactionExecutor:2] … PartitionSerializationException: Failed to serialize partition key '3' on table 't' in keyspace 'ks'.` at `SortedTableWriter.append(:157)` ← `CompactionAwareWriter.realAppend` ← `CompactionTask.runMayThrow(:224)`; `Caused by: java.nio.BufferOverflowException` at `DataOutputBuffer.validateReallocation(:153)` | `R3/compact.out`, `system-grep.txt`, `system.log.gz` lines 330–360 |
| | SSTables after | **8**, 2,349,022,324 B (the same 8 `nb-1..8-big-Data.db`); no new SSTable | `R3/tablestats-after.txt`, `ls-after.txt` |
| | direct | baseline 2,410,477,218; … 1,719,946,576 → transient **3,867,430,215** (1.72 s) → plateau **2,147,483,748 for 0.32 s** → back; after −144,002 (median of the 17,223 samples > 2 s after the failure) | `R3/summary.txt`, `direct.csv` |
| | node | stayed up: `tablestats` and `compactionhistory` answered after the failure; clean `stopdaemon`; no `OutOfMemory`/`Direct buffer memory` line | `R3/commands.log`, `system-grep.txt` |
| all | RSS max | 14.8 / 19.1 / 19.2 GB (12 GiB heap pre-touched) | `R*/rss.csv` |

### 4.2 Conclusion and logic

1. **Validity.** The limit was reached and passed at both tiers: U1 2,100 MiB, U2 N = 2,049/2,240 and R3 put more than 2,147,483,639 B into the buffer [observed: `unit/U1-2100.out` position = 2,147,483,639 at the throw; `R3/writer.log` 2,240 entries]. Each row was built as designed: 1 row per partition, 8 SSTables before every compaction, no mutation-size error [observed: `R*/tablestats-before.txt`, `R*/writer.log`, `system.log.gz`]. Hold-fixed settings confirmed: `DIRECT` allocation (property unset, `allocate_type=null` in the U2 header) except c2; threshold 64 except c1 [observed: `unit/*.out` header lines]; node `-Xmx12G -XX:MaxDirectMemorySize=8G`, one compactor, chunk cache off [observed: `R*/jvm-flags.txt`, `cassandra.yaml.used`]. Fresh JVM per unit run (U1 starts at capacity 128) [observed: `CAP chunk=0 capacity=128`]. **Valid.**
2. **Readings.** Nothing contradicts anything else. Two notes. (a) The cluster baseline direct grew with the bytes written before it (0.64 / 2.05 / 2.41 GB after 0.59 / 2.00 / 2.35 GB of writes) and was flat within the 4 s window (min = max) [observed: `R*/summary.txt`]; the source of that memory was not investigated (commit log is `mmap`; not the scratch buffer, which is back to ≤ 1 MiB). The readings are above that baseline and it returns to it exactly, so it does not affect B3g. (b) The c3 OOM happened at the expansion from ≈ 1.72e9 (the shifted sequence of the A3 amendment), where B2f c3 names 1,528,823,808; the B2f c3 line was not separately amended, and the A3 amendment covers the sequence for U2 [inferred: same arithmetic as U2 2,240].
3. **Matched row.** Unit, B2g row 1: "U1 2,100 MiB throws at position 2,147,483,639; capacity never > that; U2 N≥2,049 fails with PSE ← BOE through `SortedTableWriter.append`" — U1 2,100: BOE at position 2,147,483,639, max capacity 2,147,483,639 [observed: `unit/U1-2100.out`]; U2 2,049 and 2,240: PSE ← BOE with `validateReallocation` and `SortedTableWriter.append` in the stack [observed: `unit/U2-2049.out`, `U2-2240.out`]. Also B2g row 2 (N = 2,046 succeeds, 2,049 fails: boundary at the cap) [observed: `.out`/`.ls`], row 6 (c1 changes the sequence — pure doubling to 1,073,741,824 — but not the throw position 2,147,483,639) [observed: `c1-U1-2100.out`] and row 7 (c3: OOM Direct instead of BOE, a precondition) [observed: `c3-U2-2240.out`]. Memory bound: peak 3,867,439,949 ≤ 4.0e9 line and = last pre-saturation level + 2,147,483,639 exactly; back to +130 B after the failure [observed]. Cluster, B3g row 1: "R3 fails with PSE ← BOE; direct plateau ≈ 2.15e9 B, max ≤ 4.0e9 B (amended); back to baseline" — PSE key '3' ← BOE at `validateReallocation` [observed: `R3/system-grep.txt`, `system.log.gz`]; plateau 2,147,483,748 above baseline [observed: `R3/summary.txt`]; max 3,867,430,215 [observed]; after −144,002 [observed]. And row 2 (R2 succeeds with the same plateau, held 11.89 s) [observed: `R2/summary.txt`, `tablestats-after.txt`].
4. **Excluded rows.** B2g row 3 (N = 2,240 succeeds or Data.db > 2.15 GB): N = 2,240 failed, largest Data.db 2,145,419,249 [observed]. B2g row 4 (peak > 4.0e9 or no return): peak 3.867e9, return to +130 B [observed]. Without the audit's amendment 1 this row would have read "claim wrong" on 3.867e9 > 3.7e9 — the amendment was made before any reading and from source alone (§1 finding 1); the readings match the amended arithmetic to the byte, which they would not do if the bound were something else. B2g row 5 (another exception at default options): at default options every failure is PSE ← BOE; the only OOM is c3, where it is the designed precondition [observed]. B3g row 3 (R3 succeeds with a 2.35 GB row): compaction rc 2, 8 SSTables left [observed]. B3g row 4 (direct > 4.0e9 or not released): 3.867e9, released [observed]. B3g row 5 (OOM / node death): none, node answered after the failure [observed]. B3g row 6 (mutation-size errors or split row): none; 8 SSTables of 40/136/160 updates as designed [observed]. B3g row 7 (direct does not move in R1/R2): it moved to 0.764e9 and 2.147e9 [observed].
5. **Observed vs. inferred.** The conclusion depends on one inferred statement: in U2 and the cluster the scratch buffer's capacity is read from the direct-pool level (B2d/B3d gap). Support: in U1 the capacity is read directly and the direct level equals it (the 2,147,483,639 plateau, the 3,676,307,447 peak = 1,528,823,808 + 2,147,483,639) [observed: `U1-2047.out`]; in U2/cluster the levels match the source-derived shifted sequence to within 3.3 KB (1,719,956,310 / 1,719,946,576 vs. 1,719,953,028 for a 16-byte first-cell offset) and the saturated level is 2,147,483,639 + 2 B (U2) or + 109 B (cluster) [observed: `LEVEL` lines, `summary.txt`]; and the throw comes from `validateReallocation` exactly as the capacity reaches the cap [observed: stacks]. The p0 = 16 B offset itself is inferred from the arithmetic, not read.
6. **Deviations and gaps.** §2 deviations 1–4: none changes a reading. The cluster plateau in R3 lasted 0.32 s: the filed 1 s `sjk` sampler would very likely have missed it, so the B3d amendment was needed for the row-1 evidence. Heap for the merged row (A4) was not a question of B1 and is only recorded (node heap peak 9.08 GB in R3, `R3/summary.txt`).
7. **Core question.** The cap cannot be varied (A1), so the design sweeps the operand across it (A group). Below the cap usage follows the operand (U2 1,400 → 2.87e9 peak, 1,719.9e6 buffer; R1 → 0.764e9; R2 → 2.147e9) and the write succeeds (parts 1, 3); at and above it the buffer stops at exactly 2,147,483,639 B, the disallow branch fires (`validateReallocation` → BOE → PSE at the given line `SortedTableWriter.append`), the write or compaction fails, and the memory is released (parts 3, 4). **The constant caps the scratch buffer at 2,147,483,639 B (direct memory, ≈ 3.87e9 B transient during the last copy), on the offline-writer path and on a real node's compaction path.**

**Conclusion (one line):** unit B2g row 1 (with rows 2, 6, 7) — **confirmed**; cluster B3g row 1 (with row 2) — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Every file below was re-opened after the run (local copies in `run1/`), not recalled.

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `unit/U1-2100.out` (`THROW … position=2147483639`), `unit/*.out` headers (`allocate_type=null`, JVM args), `R*/tablestats-before.txt` (8 SSTables each), `R*/writer.log` (40/136/160 updates, 8 `FLUSH … rc=0` each), `R*/system.log.gz` (0 mutation-size lines), `R*/jvm-flags.txt`. |
| 2. Readings | yes | `R*/summary.txt` baselines min = max within the window; the baseline growth is recorded as unexplained, not used. `c3-U2-2240.out` `LEVEL` tail 1,146,637,541 → 2,866,593,849 → 1,719,956,310 → 128 and its stack (`allocate(:87)` ← `expandToFit(:178)`) confirm where the OOM happened. |
| 3. Matched row | yes | Re-read B2g/B3g rows 1–2 in `case-amended.md` (the frozen text) against `U1-2100.out`, `U2-2049.out`, `U2-2240.out` (`SortedTableWriter.append(SortedTableWriter.java:157)`, `validateReallocation(DataOutputBuffer.java:153)`, `UnfilteredSerializer.serialize(` twice per stack), `.ls` (`total 0`), `R3/system-grep.txt`, `R3/system.log.gz` lines 330–360, `R3/summary.txt`, `R3/tablestats-after.txt`. |
| 4. Excluded rows | yes | Each excluded row checked against the same files; for B2g/B3g row 4 the threshold used is the frozen 4.0e9, set at 02:10:49Z (`run1/frozen-sha256.txt`) before the first reading at 02:16:26Z (`unit/commands.log`). |
| 5. Observed vs. inferred | yes | The one load-bearing inference (capacity from the direct level) is supported by U1's direct `capacity()` readings and by the byte-level agreement in `U2-2046.out` (3,867,439,949 = 1,719,956,310 + 2,147,483,639) and `R2/summary.txt` (3,867,430,215 = 1,719,946,576 + 2,147,483,639). |
| 6. Deviations and gaps | yes | §2 deviations re-checked against `run1/cluster/R*/commands.log` (the 5.5 min idle after `COMPACT_END`), `build.log`. |
| 7. Core question | yes | The steps go from the operand sweep (A), through the success/failure bracket and the throw site, to the cap and the release, as the B1 hypothesis and B2/B3 tests map them (§1.1 group B). |

### 5.2 Run 2?

**No** — decided 2026-11-29. The conclusion rests on observed statements (throw position, exception and stack, file listings, success/failure) and one inference that two independent readings support byte-exactly; nothing refutes the case or confirms a bypass; the unit and cluster tiers agree.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested** (B1, with the 2026-11-29 amendment to its memory figure): serializing a row body for an SSTable never makes the scratch buffer larger than `MAX_ARRAY_SIZE` = 2,147,483,639 B; a row body above that makes `SortedTableWriter.append` fail with `PartitionSerializationException` (cause `BufferOverflowException`); direct memory for that buffer peaks at the last pre-saturation capacity plus 2,147,483,639 (≈ 3.87e9 B for a row body, < 4.0e9) and returns to baseline after the failure; a row body just below the limit is written successfully. "Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 ("claim confirmed: the constant caps the buffer and stops the write"), with row 2 (boundary 2,046 ok / 2,049 fails), row 6 (c1: growth path changes, throw position does not) and row 7 (c3: the JVM direct limit binds first, a precondition) | caps | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** — B3g row 1 ("the constant caps the scratch buffer on the real node"), with row 2 (R2 positive control reaches the same plateau and succeeds) | caps | run 1 + self-check | 2026-11-29 |

**Precondition recorded (B2g row 7):** with `-XX:MaxDirectMemorySize` below ≈ 3.87e9 B plus baseline (c3: 3 GiB), the write dies with `OutOfMemoryError: Direct buffer memory` before the constant's check; the cap is then the JVM's, not this constant's. On a node, `cassandra-env.sh` computes the default `MaxDirectMemorySize` as a quarter of system RAM (half the computed heap; 15,872 MiB at most with G1; `conf/cassandra-env.sh:58-67`) unless `MAX_DIRECT_MEMORY_SIZE` is set, so on a machine with less than roughly 16–24 GiB of RAM (3.87e9 B plus a direct baseline like this run's 0.6–2.4 GB) the JVM limit would bind before the constant; what an OOM on a compaction thread then does to the node (`JVMStabilityInspector`) was not tested.

**Feedback filed:** section D of the amended case file (`~/writeup-ext/out/o169/case-amended.md`) is filled; the 15 dated audit amendments are in the same file. Nothing is committed (the run was told not to edit the repo); the filed case file, `_INDEX.md` and HANDOFF are for the caller to update. sha256 of the amended file with section D filled: see the line below.

**sha256 of `case-amended.md` with section D filled:** `56452e4dba27b44ed1b4855725e1376d5bc021a0d9042c078da70779cd5f01dd` (the frozen pre-run version is `5f98e5c3…` in §1; B1 to B3h are byte-identical between the two, only section D differs).
