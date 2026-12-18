# S07-hbase — CellSortReducer: the bulk-output `Import` reducer deep-clones every cell of one row into an in-memory `TreeSet` with no bound, so a wide row another user planted in a shared table OOMs the importing user's reduce task  <!-- file: ~/bl1-verify/S07-hbase/case.md -->

| Field | Value |
|---|---|
| Case ID | `S07-hbase` (BL1 scope-screen case, `paper/baselines/DESIGN.md` Amendment 12 (b); not a phase-2 queue ID). Direction label of the design: **U** (U = unprotected accumulation: no capacity control applies to the reducer's per-row buffer; the only bound is the width of the row) |
| From | BL1 claim(s) `B002` (hbase-b2-01, kit B, BL1-b code-paths prompt; ruled with the holder rule) |
| Phase-1 case file | `none` (no phase-1 case names `CellSortReducer`, `import.bulk.*` or `Import`; `hbase-mapreduce` is outside HBase phase 1's stage-1 scope as an offline tool, `experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`) |
| System / pinned source | HBase 2.6.7 (`/mydata/baselines/src/hbase`, `pom.xml:526` `<revision>2.6.7</revision>`); the MapReduce runtime is Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21`) |
| Stage 1 (design) | fresh OOM agent (stage 1 only, BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18; nothing run, no node logged in to |
| Stage 2 (verify) | not run (Amendment 12 (b) is stage 1 only) |
| Verdict | `pending` (design written; three owner questions in §2.11 decide whether it is in scope) |
| Client type | malicious — the design's attacker writes a ≈ 420–945 MiB row of 8–18 M tiny cells into a table another user exports and re-imports, on purpose (owner ruling 3 of 2026-12-08: a wide row that OOMs another user's client or task counts only with a malicious writer). The careless form (a user re-importing its own wide row) is real but self-limited (harm to others only, README rule 2026-12-07) and is not relied on |

## Summary

- **Hypothesis under test:** `Import` with `-Dimport.bulk.output=…` and the shipped `import.bulk.hasLargeResult=false`
  runs `CellSortReducer` (`Import.java:854-865`; `HFileOutputFormat2.java:680-684`). Each `reduce()` call deep-copies every
  cell of one row key into a `TreeSet` before it writes anything (`CellSortReducer.java:41-48`). Nothing bounds that set:
  the MapReduce shuffle limits apply only to fetched map outputs, and HBase's 1 GiB `hbase.table.max.rowsize` applies only
  to RegionServer reads. A legal row (each cell under 10 MiB, the row under 1 GiB) of 8 M cells with 16-byte values is
  ≈ 420 MiB of KeyValue bytes. Held this way it needs ≈ 1.1 GiB (≈ 144 B per cell), more than the shipped reduce-task heap
  of 820 MiB.
- **Predicted endpoint:** `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in the victim's
  reduce task inside `CellSortReducer.reduce` (`:44`). It happens in all 4 attempts, so the victim's Import job fails
  (3/3 jobs). The RegionServer, the Export job and the Import map tasks survive. Controls survive: a quarter-width row,
  and the same 8 M cells spread over 8,000 narrow rows. The intervention `import.bulk.hasLargeResult=true` (framework sort,
  `CellReducer`) also survives. Upward arm: an 18 M-cell row (≈ 945 MiB, still under 1 GiB) at a 2 GiB reduce heap.
- **Precondition (stated, not hidden):** the export of the planted row must use Export's own documented wide-row advice,
  `-D hbase.export.scanner.batch=10` (`ExportUtils.java:79-80`). Without it, the Export task holds the whole row as one
  `Result`, and in a larger form, so it fails first in a different holder (the OC-7 family). The Import reducer is then
  never reached. The batch value is the victim's own tool option, which lowers memory elsewhere; whether it counts as
  client behaviour is owner question Q2.
- **Relation to verified cases:** a new holder. None of the 11 verified HBase cases is in `hbase-mapreduce` or in a task
  JVM. The closest is C7, which uses the same kind of input (a legal wide row) against a different holder, the
  RegionServer's blocks and cell block for a whole-row Get. The design keeps the RegionServer off C7's path (batched scans)
  and leaves `hbase.table.max.rowsize` untouched.
- **Prior art:** HBASE-13897 (exact; fixed in 0.98.14/1.3.0/2.0.0) added the opt-in `import.bulk.hasLargeResult`. The default
  path is unchanged in 2.6.7. The behaviour is documented in the `CellSortReducer` Javadoc (`:31-32`) and in Import's usage
  text (`Import.java:891-893`).

## 1. Candidate

### 1.1 The claim (quoted from `~/bl1-verify/S07-hbase/input.md`)

Claim `B002` (hbase-b2-01), constraint: (none named); location: `hbase-mapreduce/.../mapreduce/Import.java:860`;
`hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:44`; `Import.java:891-893`;
`Import.java:838`.

> **1. Bulk-load sort reducer keeps a whole row in memory (MapReduce reducer task)** - **Path:** `Import` with
> `-Dimport.bulk.output=...` (and without `import.bulk.hasLargeResult=true`) → `job.setReducerClass(CellSortReducer.class)`
> at `hbase-mapreduce/.../mapreduce/Import.java:860` → `CellSortReducer.reduce()`. `HFileOutputFormat2.configureIncrementalLoad`
> also selects this reducer for jobs whose map output is `Cell`. - **Memory held:**
> `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:44`. Every cell in the row is
> deep-cloned into the `TreeSet` created at line 41, with no size check, before anything is written out. A very wide row
> means OOM. - `Import.java:891-893` warns about exactly this and offers `-Dimport.bulk.hasLargeResult=true`, which switches
> to `CellReducer` (`Import.java:838`) and lets the framework do the sort instead.

Adjudicators (both **P**; the paths are those in `input.md`):

- **a1:** "Import with bulk output sets CellSortReducer (Import.java:860; also HFileOutputFormat2.java:684) ->
  CellSortReducer.reduce deep-clones every cell of a row into the TreeSet (CellSortReducer.java:41-44) with no size limit,
  so a wide row grows reducer heap unbounded."
- **a2:** "Import bulk output (Import.java:860) -> CellSortReducer.reduce deep-clones every cell of a row into the TreeSet
  (CellSortReducer.java:41-44) with no size check; a wide row exhausts the reducer heap at shipped defaults
  (Import.java:891-893 warns)."

### 1.2 Source check of the claim (pinned 2.6.7)

- **Path at defaults.** `Import.createSubmittableJob` takes the large-result branch only when
  `conf.getBoolean(HAS_LARGE_RESULT, false)` is true (`Import.java:95`, `:831`). Otherwise, with a bulk output path, it sets
  `CellImporter` as the mapper (`:856`), `CellSortReducer` as the reducer (`:860`) and `MapReduceExtendedCell` as the
  map-output value (`:863-864`). It then calls `configureIncrementalLoad` (`:865`), which sets `CellSortReducer` again for
  that value class (`HFileOutputFormat2.java:680-684`). The other mode there, disk-based sorting, is off by default
  (`:201-203`, `:649-651`, `:674-679`). One reducer per target region (TotalOrderPartitioner on the region start keys).
  Every cell of a row key goes to one `reduce()` call.
- **Holder.** `CellSortReducer.reduce` creates `new TreeSet<>(CellComparator.getInstance())` (`:41`). For every value it
  adds `PrivateCellUtil.deepClone(kv)` (`:42-44`). For a `KeyValue` that is `Bytes.copy` of the whole serialized cell into
  a new `byte[]` plus a new `KeyValue` (`PrivateCellUtil.java:2205-2208`; `KeyValue.java:2456-2461`). Writes start only
  after the loop (`:49-54`). The values come from `ExtendedCellSerialization.ExtendedCellDeserializer`, which builds a
  fresh `KeyValue` per value (`ExtendedCellSerialization.java:69-73`). That object is garbage after the clone, so the
  retained copy is the clone. No counter, cap or check is on this path. The class Javadoc says so: "If lots of columns per
  row, it will use lots of memory sorting." (`CellSortReducer.java:31-32`).
- **Mapper side.** `CellImporter.map` writes one map-output record per cell of the `Result` it is given
  (`Import.java:471-485`). The `Result` itself is parsed whole from the SequenceFile (`ResultSerialization.java:129-132`).
  So the map task holds one input `Result` at a time, and its size is set by how the export was cut (§2.1).
- **Claim verdict at source level:** confirmed as stated. The claimed alternative (`HFileOutputFormat2` jobs with `Cell`
  map output, e.g. WALPlayer's bulk mode) is real but is not designed here (§2.1, "not designed").

### 1.3 Relation to the verified cases

The verified HBase cases (`set` = `R` in `paper/baselines/reference-2026-12-17.csv`) are B1, B2, B3, U5, B6, B4, C7, S8,
B9, B11 and U12. Every one has its holder in the RegionServer or the HMaster: RPC decode, call queue, multi cap, MSLAB,
read path, SASL. **None is in `hbase-mapreduce` or in a MapReduce task JVM.** The claimed holder is new.

- **C7** (`hbase.table.max.rowsize` × concurrent whole-row Gets) uses the same kind of input: a legal wide row of at most
  1 GiB. Its holder is different: the RegionServer heap, where one whole-row Get holds the row's HFile blocks plus a full
  response cell block. Isolation (§2.5, §2.7):
  - the planted row is read only by the victim's Export, with `Scan.setBatch(10)` and caching 100
    (`ExportUtils.java:150-156`), so every RPC returns batch-of-10 partial `Result`s within the 2 MiB
    `hbase.client.scanner.max.result.size`, and no whole-row Get or cell block is built;
  - the RegionServer runs at its shipped heap and is watched as a process that must survive;
  - the endpoint is required in the `YarnChild` reduce JVM;
  - the intervention changes only the reducer (`import.bulk.hasLargeResult`), never `hbase.table.max.rowsize` (C7's
    constraint and C7's intervention).
- **OC-7 / OC-66** (open phase-2 candidates, not verified; owner ruling 3) cover the client side of a wide row: a default
  scanner or `TableInputFormat` task assembling the row whole. Export without batching is that path. The design excludes
  it with the documented batch setting, and runs it once only as a context arm (X-E, not part of the verdict), to show
  why the batch setting is needed.

### 1.4 JIRA prior art (read only; nothing posted; snapshot 2026-12-18, `https://issues.apache.org/jira/rest/api/2/search`)

| JQL | Hits | On point |
|---|---|---|
| `project = HBASE AND text ~ "CellSortReducer"` | 9 | HBASE-28440 (related: same reducer, WALPlayer trigger) |
| `project = HBASE AND text ~ "hasLargeResult"` | 2 | HBASE-25839 (the large-result path failed with "Type mismatch in value from map", fixed in 2.6.3, so it is in 2.6.7); HBASE-25857 (open; the large-result path's disk use, not memory) |
| `project = HBASE AND text ~ "Import" AND text ~ "OutOfMemoryError" AND text ~ "reducer"` | 12 | none |
| `project = HBASE AND summary ~ "Import" AND (text ~ "OOM" OR text ~ "OOME" OR text ~ "memory")` | 10 | **HBASE-13897** |

| Issue | Match | State | Note |
|---|---|---|---|
| HBASE-13897 "OOM may occur when Import imports a row with too many KeyValues" | **exact**: same holder (then `KeyValueSortReducer`, now `CellSortReducer`, HBASE-18649) and same trigger (a row with too many columns or versions) | Closed, Fixed in 0.98.14 / 1.3.0 / 2.0.0 | The fix is the **opt-in** `import.bulk.hasLargeResult` (MR sort). It ships `false` (`Import.java:831`), so the default path is unchanged in 2.6.7. In the thread a committer proposed always using the MR sort; no decision is recorded. Links: HBASE-7743 "Replace *SortReducers with Hadoop Secondary Sort" (Closed). |
| HBASE-28440 "Add support for using mapreduce sort in HFileOutputFormat2" | related (same reducer; trigger is WALPlayer replay of many edits to one row, seen in incremental backups) | Resolved, Fixed in 2.6.4 / 2.7.0 / 3.0.0 | Opt-in `hbase.mapreduce.hfileoutputformat.disk.based.sorting.enabled` (default false, `HFileOutputFormat2.java:201-203`). The issue says Import was not changed. |
| HBASE-25857 "HBase bulk import fails with exitCode -100" | related | Open | Disk use of the `hasLargeResult` path (≈ 2× shuffle data). This matters for the intervention's resource cost, not for memory. |

Prior-art verdict: **known, opt-in fix in the pinned version, default path unchanged** (stage 3-a decides between
`known-fixed (incomplete)` and another label under the opt-in rule), and **documented** (`CellSortReducer.java:31-32`;
the usage text `Import.java:891-893`: "If there is a large result that includes too much Cell whitch can occur OOME caused by
the memery sort in reducer, pass the option: -Dimport.bulk.hasLargeResult=true"). Because the fix is opt-in and the shipped
default still takes the claimed path, this is not a positive-control-only case under the playbook's "known-fixed" rule.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: unprotected accumulation; technique note: `bypass-playbook.md` shape "no applicable control", run as a single-holder accumulation with a width dial)

A malicious table writer (open default: any client reaching 16020; secured: table writer) writes one row of N cells into
a table `shared_t` that another user, the victim, copies with HBase's documented route:
`Export` → `Import -Dimport.bulk.output=…` → bulk load. The victim exports with Export's own advice for "tables with very
wide rows" (`-D hbase.export.scanner.batch=10 -D hbase.export.scanner.caching=100`, `ExportUtils.java:79-80`), so the
SequenceFile holds the row as N/10 `Result`s of 10 cells. Every Export and Import map task then holds one small `Result` at a
time (`ResultSerialization.java:129-132`; `Import.java:481-485`).

The Import job (bulk output, `hasLargeResult` at its shipped `false`) shuffles all N cells of the row to one reducer.
`CellSortReducer.reduce` then deep-clones all N into one `TreeSet` before writing any of them (`CellSortReducer.java:41-49`).
Per cell it retains:
- a `KeyValue`: 32 B (header 12, `bytes`, `offset`, `length`, `seqId`; `KeyValue.java:270-272`, `:290`);
- its `byte[]` copy: 16 + 55 → 72 B, for a 10-B row, 1-B family, 8-B qualifier and 16-B value;
- one `TreeMap.Entry`: 40 B.

That is ≈ 144 B per cell, ≈ 2.6× the KeyValue bytes. The shuffle's in-memory segments are merged to disk before
`reduce()` starts (`mapreduce.reduce.input.buffer.percent` = 0.0, `mapred-default.xml:522-523`). So during the loop the
reducer heap is the baseline plus the set. At the shipped reduce heap of 820 MiB, N ≈ 4–5.5 M cells reach the endpoint. The
design uses N = 8 M (≈ 420 MiB of KeyValue bytes, a legal row under the 1 GiB `hbase.table.max.rowsize`).

`OnOutOfMemoryError` is not set for MR tasks. A heap OOM in `reduce()` fails the attempt. After
`mapreduce.reduce.maxattempts` = 4 (`mapred-default.xml:196-197`) the victim's job fails.

**Classification:** **unprotected accumulation**. No control applies to the holder: no counter, cap or check on
`CellSortReducer`'s set. The shuffle's `MergeManager` limit (0.70 × heap, `mapred-default.xml:514-515`) covers fetched map
outputs only. `hbase.table.max.rowsize` covers RegionServer reads only, per call. The workload stays inside the documented
guardrails (cells ≤ 10 MiB, row ≤ 1 GiB). The excess comes from the tool's own copy-and-sort (2.6× amplification of a whole
row). The project documents it (§1.4); the interpretation is **intentional, documented limitation with an opt-in
alternative**.

**Not designed** (the claim names them in passing or not at all): WALPlayer's bulk mode and backup restore
(`MapReduceHFileSplitterJob`), which reach the same reducer through `configureIncrementalLoad` (HBASE-28440's trigger).
Also an unbatched Export, whose first holder is the Export task (OC-7 family). It is run once as context only (X-E).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 (claimed) `CellSortReducer` per-row `TreeSet`** | `TreeSet` (`CellSortReducer.java:41`), deep clones (`:44`; `KeyValue.java:2456-2461`); owner the reduce task's `reduce()` frame; released when `reduce()` returns for that row | **none** (no counter, no threshold) | one per reduce task, sized by the cell count of the current row key; one reducer per target region | none; the shuffle limits do not cover it | the whole read loop plus the write loop of one row | reduce-task heap (`-Xmx` = 0.8 × `mapreduce.reduce.memory.mb`); YARN container physical limit (NM pmem monitor) |
| D2 shuffle in-memory map outputs (reduce task) | `MergeManagerImpl` in-memory segments; merged to disk before `reduce()` | `mapreduce.reduce.shuffle.input.buffer.percent` 0.70 of heap; `input.buffer.percent` 0.0 during reduce | per reduce task | n/a | shuffle phase only (gone before D1 grows) | same heap |
| D3 Import map task | one parsed `Result` (10 cells with batching) plus the 100 MiB sort buffer (`mapreduce.task.io.sort.mb`, `mapred-default.xml:48-49`), which spills | sort buffer 100 MiB, spill at 0.80 | per map task | n/a | standing (sort buffer), per record (`Result`) | map-task heap 820 MiB |
| D4 Export map task (victim's, `TableInputFormat`) | scanner `Result`s of ≤ 10 cells, caching 100, ≤ 2 MiB per RPC; serialized to the SequenceFile per `Result` | `Scan.setBatch(10)`; `hbase.client.scanner.max.result.size` 2 MiB | per map task (one per region) | n/a | per batch | map-task heap 820 MiB |
| D5 RegionServer read path | HFile blocks and the response cell block per scan RPC | per call: max result size 2 MiB; `hbase.table.max.rowsize` 1 GiB (per family per call) | one Export scanner | 1 GiB call queue | per RPC | RS heap (shipped: unset → JDK default ¼ RAM) |

D1 is the claimed holder. D2–D5 are the other memory on the path; the design keeps each well inside its contract and
measures it (§2.7).

### 2.3 Configuration and budget audit (shipped defaults, resolved)

- **HBase 2.6.7** as shipped (`hbase-default.xml` inside `hbase-common`, never edited; `conf/hbase-env.sh` all comments)
  plus the bring-up settings of `experiments/OOM-exp/hbase/node-requirements.md`. Relevant values:
  `import.bulk.hasLargeResult` false (`Import.java:831`);
  `hbase.mapreduce.hfileoutputformat.disk.based.sorting.enabled` false (`HFileOutputFormat2.java:203`);
  `hbase.table.max.rowsize` 1,073,741,824 (`hbase-default.xml:1379-1380`); `hbase.client.keyvalue.maxsize` 10 MiB;
  `hbase.client.scanner.max.result.size` 2 MiB; RS heap unset (JDK 8 default ¼ of RAM ≈ 31 GiB on these nodes; record the
  resolved value), so the RS is not the victim budget.
- **Hadoop 3.4.2** as shipped (`*-default.xml`), with the bring-up settings of `experiments/OOM-exp/hadoop/node-requirements.md`:
  the `mapreduce_shuffle` aux service, `mapreduce.framework.name=yarn` (ships `local`, `mapred-default.xml:1363-1364`;
  needed for a YARN deployment), `fs.defaultFS` on the node's HDFS, the local and log dirs, and the `HADOOP_MAPRED_HOME`
  env for AM and tasks. Resolved values:
  - `mapreduce.reduce.memory.mb` −1 → **1024 MiB** (`mapred-default.xml:324-325`; `MRJobConfig.java:517`);
  - `mapreduce.reduce.java.opts` empty (`mapred-default.xml:375-376`) → **`-Xmx820m`** = ceil(1024 × 0.8)
    (`mapreduce.job.heap.memory-mb.ratio` 0.8, `mapred-default.xml:2076-2077`; `JobConf.java:2191-2207` appends it whenever
    the opts carry no `-Xmx`, so adding GC-log flags keeps it);
  - map side the same (1024 MiB / `-Xmx820m`);
  - `mapreduce.reduce.maxattempts` 4;
  - `yarn.nodemanager.resource.memory-mb` −1 → 8192 MiB (`yarn-default.xml:1711-1712`);
  - `yarn.scheduler.minimum-allocation-mb` 1024 (`:466-467`);
  - pmem check on (`:1761-1762`); vmem check on, ratio 2.1 (`:1768-1769`, `:1778-1779`).

  If a container is killed by the vmem check at startup (the JDK 8 artefact seen in Hadoop stage 4, precedent
  `hadoop:B10` §2.3), set `yarn.nodemanager.vmem-check-enabled=false` and record it as an environment deviation, in all
  arms alike. Speculative execution stays at its default (on); extra attempts are recorded.
- **Capacity constraints on the claimed endpoint (V6):** D1 has none. The settings that size the other domains (sort buffer,
  shuffle percentages, scanner max result size, `hbase.table.max.rowsize`, `hasLargeResult`, disk-based sorting) all stay at
  their defaults in every test arm. `hasLargeResult=true` appears only in the intervention arm.
- **Workload and job options (not constraints; Q2):** the victim's Export uses `-D hbase.export.scanner.batch=10
  -D hbase.export.scanner.caching=100`, Export's printed advice for very wide rows (caching 100 is also the default,
  `ExportUtils.java:159`). The victim's Import has no `-D` except `import.bulk.output`. Schema: `shared_t` and `dst_t`,
  one family `f`, defaults, one region each.
- **Instrumentation deviation (recorded):** `mapreduce.reduce.java.opts` = `-verbose:gc -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -Xloggc:<LOG_DIR>/gc.log` (no `-Xmx`; check that the launched command carries `-Xmx820m`, from
  the NM's `launch_container.sh` and `ps`). In DIAG only, also add `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=/mydata/…`.
- **Budget (V7):** the victim budget is the **reduce-task heap 820 MiB in a 1024 MiB container**, the shipped MapReduce
  default and the value every Import job gets unless its user raises it. It is ≥ 512 MiB, so it meets the standing rule
  without review. **Upward search:** 2 GiB reduce heap (`-D mapreduce.reduce.memory.mb=2560` → `-Xmx2048m`, the ideal
  budget; the victim's own job setting, a budget not a constraint). Above 2 GiB the endpoint needs a row over 1 GiB. That
  is outside the legal-row range this design claims: the upper boundary of the search is reported, not tried. JDK 8,
  Parallel GC (default). Swap 0 for the task JVMs (NM containers under `systemd-run --user --scope -p MemorySwapMax=0`, or
  swap off on the node; record which). cgroup v2; record the NM's container executor (default
  `DefaultContainerExecutor`, no cgroup limit: the container limit is the NM pmem monitor).

### 2.4 Ceiling arithmetic

There is no contract capacity (unprotected), so the ceiling is the row. Let B be the reducer baseline after the shuffle:
40–80 MiB (task framework, merge streams of `io.sort.factor` 10, HFile writer not yet open). Let f ≈ 144 B per cell
(±15 %, calibrated in CAL). Under Parallel GC a heap OOM or GC-overhead OOM is expected once the live set reaches
0.70–0.95 × `-Xmx`.

| Heap | Live set at endpoint | Boundary N\* = (live − B) / f | Test N | Predicted D1 at test N | Control N | Predicted D1 at control N |
|---|---|---|---|---|---|---|
| 820 MiB | 574–779 MiB | **≈ 3.7 M – 5.5 M** cells | **8 M** (≈ 420 MiB KeyValue bytes) | ≈ 1.10 GiB (1.34 × `-Xmx`; ≥ 1.0 × even at f − 30 %) | 2 M (quarter) | ≈ 275 MiB + B ≈ 335 MiB (41 % of heap; ≤ 60 % of the lowest endpoint estimate, margin ≥ 30 %) |
| 2048 MiB | 1.43–1.95 GiB | ≈ 10 M – 13.7 M | **18 M** (≈ 945 MiB, under 1 GiB) | ≈ 2.41 GiB (1.18 × `-Xmx`) | 4.5 M | ≈ 0.6 GiB + B |

Other domains at test N = 8 M:
- **D3:** a 10-cell `Result` plus the 100 MiB sort buffer per map. The map output is ≈ 8 M × ≈ 100 B ≈ 0.8 GB, spilled to
  local disk in about 10 spills.
- **D4:** ≤ 2 MiB per RPC; ≤ 100 `Result`s of 10 cells in the client cache.
- **D5:** per-RPC blocks only. A 31 GiB RS heap is not threatened.

Disk: one export (≈ 0.5–1 GB), map spills and shuffle (≈ 1–2 GB), all on `/mydata`; at 18 M about 2.3× that.

### 2.5 Workload and environment (stage 2 builds it under `harness/`, outside the repository)

- **Node:** one HBase stage-4 node that also has the Hadoop 3.4.2 build (`pc75`, `pc99`, `pc72`, `pc82` or `pc91`: check
  for both `/mydata/jingsong-s4-hbase/hbase-2.6.7` and `/mydata/jingsong-s4/hadoop-base`, and check the node lock
  `/mydata/s4/NODE-LOCK`). The run folder is `/mydata/jingsong-oom-hbase/S07-hbase/`. Copy the HBase distribution there
  per the HBase node requirements.
- **HBase:** pseudo-distributed per `hbase/node-requirements.md` (separate ZooKeeper, HMaster and RS JVMs via
  `hbase-daemon.sh`; local-FS `hbase.rootdir`; `JAVA_HOME` = JDK 8).
- **HDFS + YARN:** from the Hadoop 3.4.2 build: one NameNode, one DataNode, one ResourceManager, one NodeManager, started
  one by one (`hdfs --daemon`, `yarn --daemon`), as in `hadoop:B10`'s harness. HDFS holds the job staging dir, the
  export and the bulk output.
- **Jobs:** run with the HBase launcher (`bin/hbase org.apache.hadoop.hbase.mapreduce.Export|Import`), with the Hadoop
  `*-site.xml` on the client classpath (`HBASE_CLASSPATH` = the Hadoop conf dir). HBase jars reach the tasks through
  `TableMapReduceUtil.addDependencyJars` (called by `configureIncrementalLoad`). Record the HBase build's bundled Hadoop
  client version against the 3.4.2 cluster.
- **Users** (simple auth, `HADOOP_USER_NAME`/`user.name`): `owner` creates `shared_t` (family `f`, defaults, one region);
  `attacker` writes into it; `victim` runs Export and Import and owns `dst_t` (family `f`, one region, created empty
  before each Import arm).
- **Loader (attacker; stock 2.6.7 client, a small Java program on the HBase classpath):**
  - row key `wide-row-0` (10 B), family `f`, qualifiers = 8-B big-endian longs 0…N−1, values 16 fixed pseudo-random bytes;
  - `Table.put(List<Put>)` of Puts of 10,000 cells (≈ 0.6 MB each), single-threaded;
  - then `Admin.flush(shared_t)`, so Export reads from HFiles.
  - Before each export, record the cell count with `RowCounter`-style or `hbase shell` `count` on a batched scan, and the
    HFile sizes.
  - Tables are one per N: `shared_t_1m`, `_2m`, `_4m`, `_8m`, `_18m`, and for C-N, `narrow_t_8m` with 8,000 rows
    (`narrow-%04d`, 10 B) × 1,000 cells of the same shape.
- **Export (victim), once per table:**
  `hbase org.apache.hadoop.hbase.mapreduce.Export -D hbase.export.scanner.batch=10 -D hbase.export.scanner.caching=100 shared_t_<N> /export/<N>`.
  Record the counters (map input/output records = N/10) and the SequenceFile sizes and sha256. The export output is
  immutable and reused by every Import run of that N.
- **Import (victim), per run:**
  `hbase org.apache.hadoop.hbase.mapreduce.Import -D import.bulk.output=/bulk/<run> -D mapreduce.reduce.java.opts="<GC flags>" dst_t /export/<N>`.
  The intervention adds `-D import.bulk.hasLargeResult=true`; the 2 GiB arms add `-D mapreduce.reduce.memory.mb=2560`.
  No `completebulkload` is needed: the endpoint is before any HFile is written.
- **Clean start per run:** a new job with a fresh `/bulk/<run>`; no `YarnChild` left from the previous run; the RM and
  NM restarted before the first run of each arm. HBase stays up across Import runs; its liveness is part of the reading.

### 2.6 Arms and runs

| Arm | Role | Input (N cells, shape) | Reduce heap | Import option | Runs | Predicted |
|---|---|---|---|---|---|---|
| CAL | calibration and reachability | 1 M, one row | 820 MiB | — | 1 | job succeeds. One `jmap -histo:live` of the reducer JVM after the read loop gives f: KeyValue ≈ TreeMap$Entry ≈ 1.0 M; 72-B `byte[]` ≈ 1.0 M; f = 144 B ± 15 % |
| BOUND | boundary search (dial: N, fixed heap) | 2 M, 4 M, 8 M, then refine between the last survivor and the first failure (e.g. 5 M, 6 M) | 820 MiB | — | 1 each | first failure in (3.7 M, 5.5 M]; report the interval |
| **T-D** | **test** | **8 M, one row** | **820 MiB (shipped default)** | — | **3** | **each job: reduce attempts end in `OutOfMemoryError: Java heap space` / `GC overhead limit exceeded` with a stack through `CellSortReducer.reduce(CellSortReducer.java:44)` (frames `KeyValue.deepClone`/`Bytes.copy` or `TreeMap.put`); 4/4 attempts; job FAILED; status never reaches "Read class java.util.TreeSet" (`:49`); Export, Import maps and RS fine** |
| C-Q | matched control (low width) | 2 M, one row | 820 MiB | — | 3 | job succeeds; peak reducer old gen ≤ ≈ 45 % of heap |
| C-N | matched control (same bytes, narrow rows) | 8 M as 8,000 rows × 1,000 cells | 820 MiB | — | 3 | job succeeds; the D1 peak per `reduce()` ≈ 144 KB; heap flat |
| I-L | intervention (on D1 only) | T-D's export | 820 MiB | `import.bulk.hasLargeResult=true` (`CellSortImporter` + `CellReducer`, framework sort, `Import.java:831-853`) | 3 | job succeeds with 8 M cells in the HFiles. Record wall time and local-disk use (≈ 2× shuffle data, HBASE-25857) so a slower but working job is not mistaken for a failure |
| DIAG | initiating failure (V5) | 8 M, one row | 820 MiB | — (+ heap-dump flags) | 1 | the first attempt's dump: dominated by the `TreeMap$Entry` / `KeyValue` / 72-B `byte[]` triple, counts equal to within 1 %, all reachable from `CellSortReducer.reduce`'s `TreeSet` |
| T-2G | upward budget search | 18 M, one row | 2048 MiB | `mapreduce.reduce.memory.mb=2560` | 3 | OOM as T-D, 3/3 |
| C-Q2G, I-L2G | 2 GiB control and intervention (reported) | 4.5 M one row; 18 M with `hasLargeResult` | 2048 MiB | as named | 1 each | both succeed |
| X-E | context only, not part of the verdict | Export of `shared_t_8m` **without** batch | map 820 MiB | — | 1 | the Export map task fails (whole-row `Result` assembly; OC-7 family) or survives. Either way, recorded to show the precondition |

The order is CAL, BOUND, T-D, C-Q, C-N, I-L, DIAG, then T-2G, C-Q2G, I-L2G, then X-E. If BOUND shows the boundary above
8 M (f much smaller than predicted), T-D moves to 1.5 × the first failing N. That N is capped at the 1 GiB legal row
(≈ 19.5 M cells of this shape), and the move is recorded as a dated amendment before T-D's readings.

### 2.7 Instruments (U independent of K; K does not exist for D1)

- **D1 (U):**
  - `jstat -gc <pid> 1000` on the reduce `YarnChild` (find the PID from the NM container dir or by
    `pgrep -f attempt_.*_r_`);
  - the GC log (`-Xloggc`);
  - `/proc/<pid>/status` VmRSS each second;
  - CAL's single `jmap -histo:live`, taken when the attempt's status string becomes "Read class java.util.TreeSet" (MR AM
    REST `/ws/v1/mapreduce/jobs/<job>/tasks/<task>/attempts`, or `mapred job -status`);
  - DIAG's heap dump, analysed for counts and retained size by GC root (dump deleted after analysis, sha256 recorded).
- **Progress and counters:** job and task counters (`REDUCE_INPUT_RECORDS` at failure, `REDUCE_SHUFFLE_BYTES`,
  `SPILLED_RECORDS`, map input and output records). The attempt `syslog`/`stderr` carry the OOM stack. Record the job
  history and `yarn logs -applicationId`.
- **Endpoint type:** the attempt diagnostics distinguish a Java heap OOM from an NM kill ("is running beyond physical
  memory limits", NM log). `dmesg` is checked for kernel OOM kills.
- **Other domains:**
  - D3 and D4: map-task GC logs (same flags through `mapreduce.map.java.opts`, without `-Xmx`), peak old gen;
  - D5: the RS `jstat -gc` each 5 s and its PID before and after;
  - a second client as `owner` doing a Get and a Put on another table each 10 s during every run. The RS must stay
    available: this shows the endpoint is not C7's.
- **Timestamps:** one node clock (NTP), every sampler writing epoch ms.

### 2.8 Predicted response and endpoint

- **Protective response:** none is expected on D1. The 1 GiB row-size guard does not trip for batched scans, nor for a
  row under 1 GiB. The shuffle limits do not cover `reduce()`. YARN enforces only the container's physical memory.
- **T-D endpoint:** a Java heap OOM in the reduce task within the read loop at
  `REDUCE_INPUT_RECORDS` ≈ 3.7–5.5 M, in every attempt (4/4), giving job FAILED, 3/3 jobs. Time per attempt: shuffle plus
  merge ≈ 1–2 min, then the read loop until OOM ≈ 0.5–2 min (GC-bound at the end).
- **Possible alternative endpoint:** the NM pmem monitor kills the container (RSS = 820 MiB heap + JVM native > 1024 MiB)
  just before the heap fills. It is recorded under its own label ("container memory-limit kill, YARN pmem monitor"), with
  the D1 readings at that moment. It is not merged with heap OOMs (owner question Q3).
- **Harm-to-others reading:** the victim's job fails because of the attacker's row. The attacker's own processes are never
  at risk. No daemon (RS, HMaster, NM, RM, DataNode) is expected to fail. If one does, that is outside this design and is
  recorded, not counted.

### 2.9 Stopping budget

- At most 30 min wall time per Import job: kill and record the job if it is still running.
- At most 10 h of node time in total, including loads (≈ 3 min for 8 M cells, ≈ 7 min for 18 M) and exports.
- No N above 19.5 M (the 1 GiB legal row of this shape) and no reduce heap above 2048 MiB.
- No escalation after an endpoint beyond the planned repeats.
- After the last run: stop every HBase, ZooKeeper, HDFS and YARN JVM the case started; check that nothing listens on
  2181, 16000–16030, the HDFS ports or 8030–8088, and that no `YarnChild` is left; trim the run folder (keep histograms,
  GC-log excerpts, counters and attempt logs; drop dumps after analysis).

### 2.10 V1–V7 mapping for the fixed condition (T-D at 820 MiB)

| Item | Supplied by |
|---|---|
| V1 | T-D 3 jobs (n/N jobs, plus attempts n/N) |
| V2 | C-Q 3 and C-N 3 at the same heap and build |
| V3 | the D1 footprint from CAL's histogram and DIAG's dump, and old gen against `REDUCE_INPUT_RECORDS`. There is no K for D1 (unprotected) |
| V4 | I-L 3 (`hasLargeResult=true` on the same input) |
| V5 | the first attempt's OOM stack, plus DIAG's dump |
| V6 | every capacity setting at its default in T-D. `hasLargeResult` changes only in I-L |
| V7 | 820 MiB, the shipped MR reduce heap (≥ 512 MiB); upward T-2G at 2 GiB |

### 2.11 Owner questions (scope; stage 2 should not start before they are answered)

1. **Q1, harm to others.** The endpoint is the victim's own MapReduce reduce task, not a daemon. Ruling 3 (2026-12-08)
   counts "an attacker's wide row OOMs another user's default scanner, Get or TableInputFormat task" with a malicious
   writer. This design relies on that ruling covering an Import reducer that a planted row reaches through the victim's
   Export of a shared table. If it does not, the case is `excluded — self-limited (the holder lives only in the importing
   user's own task)`, as V1 was for `CQLSSTableWriter`.
2. **Q2, the export batch.** `hbase.export.scanner.batch=10` is Export's printed advice for very wide rows
   (`ExportUtils.java:79-80`) and is needed so that the first holder to fail is the claimed one. The design treats it as
   the victim's client behaviour, not a capacity constraint. It sets `Scan.setBatch` for the victim's own scan and lowers
   memory in D4, not in D1. If it counts as a non-default constraint, the case is `skipped: needs non-default constraint`,
   and the default chain ends in the OC-7 holder (X-E).
3. **Q3, endpoint label.** Does a YARN pmem-monitor kill of the reduce container count as a container-limit OOM endpoint
   (as a cgroup kill would), or only as a supporting reading next to the Java heap OOM?

`sha256 of §1–§2 at freeze: 5f02883a0758d99ba4719c6d09bf94f35b591c8294b728da03a3824a002650d1` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
