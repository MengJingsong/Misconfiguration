# V2 — mutation_repair_rows_per_batch (rows) and the stream receiver's write-path batch: 100 large rows materialized before max_mutation_size  <!-- file: ~/bl1-verify/V2/case.md; proposed folder if filed: cassandra/cases/mutation_repair_rows_per_batch--cdc-stream-batch-large-rows/ -->

| Field | Value |
|---|---|
| Case ID | `V2` (BL1 verification case; design direction **bypass**, B in README "ID prefixes") |
| From | BL1 claim(s) `C008` (cassandra-r1-05, replica 1); adjudicators a1, a3 ruled **P** |
| Phase-1 case file | `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/mutation_repair_rows_per_batch-throttledunfilterediterator-maxbatchsize--autonomous.md` (repository path) |
| System / pinned source | Cassandra 5.0.9 (`/mydata/baselines/src/cassandra`, `build.xml` `base.version` 5.0.9; not a git checkout) |
| Stage 1 (design) | phase-2 OOM agent, stage 1 only (BL1 verification brief), 2026-12-17 ≈ 13:00–13:40 EST; nothing run |
| Stage 2 (verify) | pending (a fresh session) |
| Verdict | `pending` |
| Client type | careless — ordinary writes of 12 MiB blob values (each write legal, under `max_mutation_size` and the 16 MiB native frame), a table owner's `ALTER TABLE … WITH cdc = true` that 5.0.9 accepts silently with `cdc_enabled: false`, and a routine operator `nodetool repair -full`; no crafted input (owner rule 2026-12-08) |

## Summary

- **Conclusion:** pending (stage 2).
- **Root cause under test:** on the stream receiver's write path (taken for a table whose in-memory metadata says
  `cdc = true`, with `cdc_on_repair_enabled` at its default `true`), `CassandraStreamReceiver.sendThroughWritePath`
  builds each `PartitionUpdate` from up to `cassandra.repair.mutation_repair_rows_per_batch` = 100 rows of the received
  sstable. The control counts rows, not bytes; the only byte limit, the commit log's `max_mutation_size` (16 MiB), runs
  after the whole batch is on the heap. 100 rows of 24 MiB (two 12 MiB columns written separately) are ≈ 2.3 GiB of
  live `byte[]` on one `StreamReceiveTask` thread.

## 1. Candidate

**The claim (quoted from `~/bl1-verify/V2/input.md`).**

> **C008 (cassandra-r1-05, replica 1).** **`-Dcassandra.repair.mutation_repair_rows_per_batch`**. Default is 100.
> Streamed partitions that go through the write path (CDC, MVs) are split into batches of this many rows "to avoid
> OOMing". | Defined at `config/CassandraRelevantProperties.java:410` and `db/streaming/CassandraStreamReceiver.java:63`.
> Used at `:210-212`

Adjudicator paths (both **P**: plausible, matches no verified case):

> **a1:** cassandra.repair.mutation_repair_rows_per_batch (CassandraRelevantProperties.java:410,
> CassandraStreamReceiver.java:63) counts rows, not bytes: for a cdc=true table (allowed with cdc_enabled false;
> cdc_on_repair_enabled defaults true, Config.java:416, CassandraStreamReceiver.java:182,195-197) each batch of 100 rows
> is materialized by PartitionUpdate.fromIterator (:212,:221), so arbitrarily large rows make one batch exceed what 100
> rows implies.

> **a3:** The system property counts unfiltereds, not bytes (CassandraStreamReceiver.java:63 ->
> ThrottledUnfilteredIterator.java:146-148). At defaults (cdc_on_repair_enabled true, Config.java:416, plus any cdc=true
> table), repair streaming goes CassandraStreamReceiver.finished():243-245 -> sendThroughWritePath:212
> throttle(scanner,100) -> :221 PartitionUpdate.fromIterator. This builds up to 100 legal rows of up to ~16 MiB each
> (about 1.6 GiB) on the heap per receiving session before CommitLog.add:304 validateSize rejects the mutation.

**Source check (pinned 5.0.9, read 2026-12-17).**
1. *The control.* `REPAIR_MUTATION_REPAIR_ROWS_PER_BATCH("cassandra.repair.mutation_repair_rows_per_batch", "100")`
   (`config/CassandraRelevantProperties.java:410`), read once into `static final int MAX_ROWS_PER_BATCH`
   (`db/streaming/CassandraStreamReceiver.java:63`). `ThrottledUnfilteredIterator.throttle(scanner, 100)`
   (`CassandraStreamReceiver.java:212`; `db/rows/ThrottledUnfilteredIterator.java:232-257`) cuts each partition into
   slices of `count < throttle` Unfiltereds (`:146-149`, +1 close marker when a range tombstone is open, `:139-143`); a
   slice never spans partitions (`:249-251`). The assert at `:64` requires a value > 1 (`-ea` is shipped,
   `conf/jvm-server.options:109`).
2. *The holder.* Each slice becomes `PartitionUpdate.fromIterator(slice, ColumnFilter.all)` (`CassandraStreamReceiver.java:221`
   → `db/partitions/PartitionUpdate.java:190-196` → `AbstractBTreePartition.build`, `db/partitions/AbstractBTreePartition.java:304-321`:
   every row of the slice is added to one `BTree.Builder<Row>`). Each cell value is read as a fresh heap array,
   `new byte[length]` (`db/rows/UnfilteredSerializer.java:652,685` with `ByteArrayAccessor`, `db/marshal/ByteArrayAccessor.java:100-105`;
   per-value limit `max_value_size` 256 MiB, `db/marshal/AbstractType.java:594`). The code comment calls the batching an
   OOM guard: "split each partition into smaller batches … to avoid OOMing and generating heap pressure"
   (`CassandraStreamReceiver.java:209-210`).
3. *The late byte check.* `ks.apply(mutation, writeCDCCommitLog=true, …)` (`:221-224`) → `Keyspace.java:625`
   `getWriteHandler().beginWrite` → `CassandraKeyspaceWriteHandler.java:51,99` → `CommitLog.add` → `mutation.validateSize`
   (`db/commitlog/CommitLog.java:304`; `db/Mutation.java:169-177`: marks `CommitLog.OverSizedMutations`, throws
   `MutationExceededMaxSizeException`). `max_mutation_size` defaults to `commitlog_segment_size / 2` = 16 MiB
   (`config/DatabaseDescriptor.java:898-899`; `conf/cassandra.yaml:660` 32 MiB). The check comes after the batch is
   fully built; it serializes nothing first (`validateSize` computes `serializedSize`, so no second copy).
4. *When the path runs.* `finished()` (`:236-245`) calls `sendThroughWritePath` iff `requiresWritePath(cfs)`
   (`:195-200`): `cdc_on_repair_enabled && cfs.metadata().params.cdc` (`:180-183`; `Config.java:416`, default `true`),
   or `cfs.streamToMemtable()` (default `false`, `db/memtable/Memtable.java:121-124`), or MVs (MVs ship disabled,
   `conf/cassandra.yaml:1981`). The stream operation does not matter for the CDC branch (repair, bootstrap, rebuild,
   bulk load all qualify).
5. *Reachability at shipped defaults (`cdc_enabled: false`, `conf/cassandra.yaml:413`) — the decisive point.* No check
   rejects `cdc = true` when CDC is off (`cql3/statements/schema/TableAttributes.java:154-155`; `schema/TableParams.java:200-201`
   only checks the memtable). The `cdc` column is **not written** to `system_schema.tables` when CDC is off
   (`schema/SchemaKeyspace.java:597-600`), so every other node, and the same node after a restart, reads `cdc = false`
   (`SchemaKeyspace.java:1084`). But the node that **coordinates** the DDL keeps the transformation's own result in
   memory: `DefaultSchemaUpdateHandler.apply` stores `afterKeyspaces = transformation.apply(before)` (`schema/DefaultSchemaUpdateHandler.java:228-243`),
   not a re-read of the schema rows, so on that node `cfs.metadata().params.cdc` is `true` until it restarts (or a
   schema change for that keyspace arrives from another node, `:201-224`, which re-reads the rows). The phase-1 recheck
   (E3) concluded "at shipped defaults no table reaches this path" from `SchemaKeyspace.java:597-600` alone; it did not
   consider the coordinator's in-memory copy. The design's pilot step settles this first (§2, `PILOT`).
6. *Row size is not bounded at defaults.* One write is bounded by `max_mutation_size` (16 MiB) and
   `native_transport_max_frame_size` (16 MiB, `Config.java:285`); a row written by several writes to different
   columns is bounded by nothing (`partition_size_*`, `column_value_size_*`, `collection_size_*` guardrails ship
   disabled, `conf/cassandra.yaml:2121-2160`).

**Phase-1 record.** Case file above (estimate `positive`, "caps" rows per Mutation). Stage 4 (pc41, 2026-10-27,
`experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/mutation_repair_rows_per_batch-throttledunfilterediterator-maxbatchsize--autonomous.md`):
unit and cluster **Confirmed, caps**; with `cdc_enabled: true` (a non-default setting there) and 200-byte rows, 100 rows
= 41.7 KB per update (416 B per row); N = 0 built a 2,000,000-row update of 832 MB, then `MutationExceededMaxSizeException`,
failed repair, no OOM at 2 GB. It never tested large rows at the default N = 100. Its recheck (2026-11-16): "the row-count
cap does not bound bytes … undetermined in bytes for very wide rows … but the path is off at shipped defaults (E3)";
OOM-lead flag none. Open phase-1 OOM candidates with this holder: `OC-435`, `OC-446` (same case file) and `OC-693`
(`cdc_total_space-visitFile-size--autonomous`), all `open` in
`capacity-enforcement-exp/cassandra/stage5-oom-clue-find/phase1-oom-candidates.md` (not touched by this design).

**Relation to the verified cases** (rows with `set` = `R` in `paper/baselines/reference-2026-12-17.csv`). **The claimed
holder is new**: no verified Cassandra case has the stream receiver's write-path `PartitionUpdate` (no case file or
`_constraint-groups.md` row other than the phase-1 pointer names `CassandraStreamReceiver`). Nearest verified cases and
how the design keeps them out:

| Verified case | Its holder | Why it is not the holder here / isolation |
|---|---|---|
| C7 (`repair_session_space--coordinator-merkle-tree-backlog`) | coordinator Merkle trees × many validations | one repair of one table, default `repair_session_space`; Merkle trees ≤ tens of MiB; hprof bucket checked |
| U3 (`items_per_collection--whole-collection-read-materialization`), U4, U10, B17 | read-path materialization of big rows/partitions | no client reads on V in any measured lifetime |
| U12 (`sstable-row-body-scratch-DOB--appended-collection-row-compaction`), U9 | sstable writer's direct scratch DOB / row index for big rows | direct memory (endpoint here is Java heap); V writes the received sstable row by row before `finished()`; stream-receive completion is timestamped before the OOM |
| R7, S1 | 16 MiB mutations in internode DOBs / receive queues | no writes reach V: V is down while P loads, P's hints are truncated, no writes during lifetimes |
| B6, C1 (internode queues) | messaging queues | streaming uses its own channels; no mutations sent |

The intervention acts on the claimed constraint only (`-Dcassandra.repair.mutation_repair_rows_per_batch=2` on V),
with data, schema, budget and every other setting unchanged.

**JIRA prior art (read only; nothing posted; REST search 2026-12-17 ≈ 13:15 EST:
`project = CASSANDRA AND (text ~ "mutation_repair_rows_per_batch" OR text ~ "cdc_on_repair_enabled" OR text ~ "ThrottledUnfilteredIterator")`,
52 hits, the relevant ones below; plus the phase-1 survey `jira-oom-survey.csv`).**
- CASSANDRA-13299 *Potential OOMs and lock contention in write path streams* (Fixed 4.0): introduced the row-count
  throttle; survey note: "5.0.9 … throttles write-path streams by row count (100 rows), not bytes: wide rows with large
  cells/collections still form large mutations". The 100-row default is by design; its byte blindness is not discussed.
- CASSANDRA-14315 (Fixed 4.0, iterator bug in the 13299 fix, not OOM); CASSANDRA-14239 *OutOfMemoryError when
  bootstrapping with less than 100GB RAM* (Open, MVs on the write path, mechanism unclear; related).
- CASSANDRA-17666 *Option to disable write path during streaming for CDC enabled tables* (Fixed 5.0): added
  `cdc_on_repair_enabled`, default `true`.
- **CASSANDRA-19948** *Changing cdc table property can cause schema disagreement* (Patch Available, fix versions
  4.1.x/5.0.x, tested on 5.0.0): with `cdc_enabled: false` the `ALTER … WITH cdc` "silently fails to propagate. The node
  with CDC disabled shows the new property value … Other nodes never see the change"; the patch would block the ALTER
  when CDC is disabled. This is source finding 5, reported; not fixed in 5.0.9 (`TableAttributes.java:154-155`). No
  comment links it to streaming.
- **Verdict: `new`** for 100 large rows materialized by the stream write path before `max_mutation_size` at shipped
  defaults; **by design** that the throttle counts rows (13299); **known-open** for the coordinator-only `cdc` flag
  (19948), the condition that makes the path reachable. Not known-fixed, so not a positive control.

## 2. Design solution (stage 1; frozen)

**Mechanism.** Direction: **bypass** — a count control whose per-item footprint is unbounded (verification protocol:
U > C, K ≤ C, "accounting omission/mismatch"), with the byte control on the same object (`max_mutation_size`) enforced
only after the allocation (late enforcement). Technique note: `experiments/OOM-exp/bypass-playbook.md`
(protected vs suspect path on matched payload; counter vs real bytes). Two-node cluster, RF 2. Victim V missed the
writes of one partition of 100 rows, each row two 12 MiB blob columns written by separate `UPDATE`s (24 MiB per row,
2.34 GiB per partition). A table owner, connected to V, runs `ALTER TABLE v2.r2 WITH cdc = true`; 5.0.9 accepts it, does
not persist it, but V's in-memory metadata says `cdc = true` (§1 finding 5). The operator runs
`nodetool repair -full v2 r2` on V. The peer P streams the partition's sstable to V; V writes it to disk row by row
(fine), then `StreamReceiveTask` calls `finished()` → `requiresWritePath` = true → `sendThroughWritePath` →
`throttle(scanner, 100)` → `PartitionUpdate.fromIterator` reads all 100 rows (200 `byte[12,582,912]`) into one
`BTree.Builder` before `ks.apply` could reject it. At a 2 GiB heap with the shipped 16 MiB G1 regions each value takes one
humongous region: 200 regions against 128 → `OutOfMemoryError: Java heap space` on V, which kills a shared node.

**Protection map** (fixed before any run; V is the measured node).

| Domain | Holder (allocation → release) | Counter K | Limit at default | At the limit |
|---|---|---|---|---|
| **Rows per stream batch (claimed control)** | `BTree.Builder<Row>` in `AbstractBTreePartition.build` (`:310-318`) on a `StreamReceiveTask` thread, then the `PartitionUpdate`/`Mutation` (`CassandraStreamReceiver.java:221`) → released when `ks.apply` returns or throws | Unfiltereds per slice (`ThrottledUnfilteredIterator.java:146-149`); no metric — K read as V's table `Local write count` per batch (pilot) and as rows in the builder (hprof) | 100 rows (`CassandraRelevantProperties.java:410`) | slice ends, next `Mutation` starts; **no byte bound** |
| Mutation size (byte control, late) | the same `Mutation` | `serializedSize` (`Mutation.java:169-177`); meter `CommitLog.OverSizedMutations` | 16 MiB (`DatabaseDescriptor.java:898-899`) | `MutationExceededMaxSizeException` → stream/repair fails; checked **after** materialization |
| Per-value limit | each cell `byte[]` (`ByteArrayAccessor.java:100-105`) | value length | `max_value_size` 256 MiB | `IOException` on read; 12 MiB values pass |
| Write size at the client | each `UPDATE` (12 MiB) | frame / mutation bytes | `native_transport_max_frame_size` 16 MiB; `max_mutation_size` 16 MiB on P | reject one write; never reached (12 MiB) |
| Row / partition size guardrails | — | — | `partition_size_*`, `column_value_size_*`, `collection_size_*` **disabled** (`cassandra.yaml:2121-2160`) | nothing (unprotected configuration; stay disabled in arm A) |
| Stream receive (V) | received sstable written row by row (`CassandraStreamReader`, or zero-copy entire sstable, `CassandraOutgoingFile.java:181-191`); one 24 MiB row on heap at a time; writer scratch is direct | stream bytes | `stream_throughput_outbound` / `entire_sstable_stream_throughput_outbound` 24 MiB/s on P | throttles; ledger only |
| Multiplicity | one `StreamReceiveTask` per (session, table); `pooled("StreamReceiveTask", Integer.MAX_VALUE)` (`StreamReceiveTask.java:43`) | — | no cap; this design uses **one** (one repair, one table) | — |
| Merkle trees (C7's domain) | validation on V and P | `repair_session_space` | default (heap/16 at 2 GiB = 128 MiB cap) | ledger; hprof bucket |
| Memtable (V) | the rejected batch never reaches it; in arms M/I nothing is applied either | `memtable_heap_space` | heap/4 | ledger |
| Baseline (V) | system tables, caches, chunk cache (direct) | own | defaults | ledger |
| **Budget** | V's Java heap (G1) | — | `-Xmx` per arm (V7) | `OutOfMemoryError: Java heap space` |

**Configuration and budget audit.**
- **Nodes** (from root `HANDOFF.md` "Nodes and access"; stage 2 checks before use): two x86 UMass nodes of one site, e.g.
  **V = `pc72`** (40 cores, 125 GiB, `/mydata` 715 GiB, LAN 10.10.1.3) and **P = `pc75`** (40 cores, 125 GiB, LAN
  10.10.1.4); the client and the controller run on P's host outside V's scope. No ARM node in any arm. Record `free -m`,
  `nproc`, kernel, JDK (`java -version`, expected 11.0.33), cgroup v2, swap (8 GiB on; V's scope sets `MemorySwapMax=0`),
  and that no other `CassandraDaemon` runs (`ps -eo cmd | grep '[C]assandraDaemon'`).
- **Build:** `/mydata/s4/cassandra-base` (5.0.9, built per HANDOFF) on both nodes, same jar sha256 on both (record it);
  `cp -a` to `ROOT=/mydata/v2` per node (`$ROOT/tree`); pristine `conf/` saved as `$ROOT/conf-pristine`. If missing:
  copy the pinned source with `copy-source.sh` and `ant jar` (JDK 11) on local disk.
- **Every capacity constraint at its shipped default (V6)** in arm A, on both nodes: `mutation_repair_rows_per_batch`
  100 (property unset), `cdc_on_repair_enabled` true (unset), `cdc_enabled` **false**, `commitlog_segment_size` 32 MiB →
  `max_mutation_size` 16 MiB, `native_transport_max_frame_size` 16 MiB, `max_value_size` 256 MiB, size guardrails
  disabled, `memtable_allocation_type: heap_buffers` and `memtable_heap_space` unset (heap/4), `repair_session_space`
  unset, `stream_entire_sstables` true, stream throughputs 24 MiB/s, `hinted_handoff_enabled` true, `max_hint_window` 3 h,
  `num_tokens` 16, `materialized_views_enabled` false. Constraints differ only in arm I (the property) and, for the
  supplementary condition B, `cdc_enabled` (a feature switch, labelled there).
- **`cassandra.yaml` diff (environment only):** `cluster_name: v2`, `listen_address`/`rpc_address` = the node's LAN
  address, `seeds` = P's address, data/commitlog/hints/saved_caches/cdc_raw directories under `$ROOT/node/`. Save as
  `yaml.diff` per node. JMX on 7199 (local only, shipped).
- **Schema and workload choices (not constraints, labelled):** RF 2 `SimpleStrategy`; table property `cdc = true` set by
  `ALTER` through V (finding 5); rows of k × 12 MiB written as separate per-column `UPDATE`s; one full repair coordinated
  on V. **State preparation:** V misses the load because it is stopped; P's hints for V are dropped with
  `nodetool truncatehints` on P before V starts — this stands for the documented state after an outage longer than
  `max_hint_window` (3 h), with no setting changed. Stage 2 records it as a supporting deviation if the reviewer does
  not accept the equivalence (label then `diagnostic`).
- **Budgets (V7; standing rule: heap ≥ 512 MiB meets V7, 2 GiB ideal; search upward):**
  - `cassandra-env.sh` on a 125 GiB node with G1 (`USING_CMS` ≠ 0 → `heap_limit` 31744; `conf/cassandra-env.sh:51-67`):
    **auto heap 31,744 MiB, auto direct 15,872 MiB**. With `MAX_HEAP_SIZE` hand-set and `MAX_DIRECT_MEMORY_SIZE` unset
    the direct limit stays the calculated **15872M**; record `-Xmx` and `-XX:MaxDirectMemorySize` from `ps`.
  - **V primary heap 2 GiB** (`MAX_HEAP_SIZE=2G`, `HEAP_NEWSIZE` irrelevant under G1): what `cassandra-env.sh` resolves
    on a 4 GiB node; the ideal budget. Shipped `jvm11-server.options`: G1, `G1HeapRegionSize=16m`, `G1NewSizePercent=50`
    (`:63-74`); shipped `HeapDumpOnOutOfMemoryError` (`jvm-server.options:120`).
  - **Upward search:** 4 GiB (8 GiB node) and 8 GiB (16 GiB node); 16 GiB only if the owner extends the stopping budget.
  - **No container budget.** V runs in `systemd-run --user --scope -p MemoryMax=<heap + 15872M + 8G> -p MemorySwapMax=0`
    for isolation only; a scope `oom_kill` (`memory.events`) makes the lifetime **invalid**.
  - **P (not measured):** heap 16 GiB, direct auto, its own scope; P must stay up through every lifetime.
  - **Heap dumps:** on (shipped) at 2G and 4G, written to the run directory, analysed then deleted (keep `ls -l` line and
    summaries); off at 8G (`-XX:-HeapDumpOnOutOfMemoryError` appended after the shipped flag; check on `ps`). Disk gate
    before each V lifetime: `/mydata` free ≥ 2 × (partition size) + heap + 10 GiB.

**Ceiling arithmetic.**
- *Per value:* `byte[12,582,912]` (12 MiB) + 16 B header; ≥ 8 MiB = half a 16 MiB region → humongous, **one region
  (16 MiB) per value** at every heap tested. Per row: k values + `BTreeRow`/`BufferCell`/clustering ≈ 0.3 KB (stage 4:
  ≈ 220 B + value bytes per row).
- *One batch* (100 rows, the whole partition here): bytes ≈ k × 1,200 MiB; regions = 100 k.
- *V at 2 GiB* = 128 regions; baseline (idle 2-node, small system tables) ≈ 150–300 MiB ≈ 10–19 regions; Merkle trees
  ≤ 8 regions transient. k = 1 (table `r1`): 100 regions + baseline ≈ 110–119 of 128 → survive with GC thrash or OOM
  (band; predicted survive, then `MutationExceededMaxSizeException`). **k = 2 (table `r2`): 200 regions = 1.56 × the
  heap → OOM certain** if the path is taken (≈ 110–118 values held at the failure).
- *Upward:* k = heap / 1 GiB keeps the same 1.56 × region ratio: 4G (256 regions) with k = 4 (`r4`, 400 regions,
  4.69 GiB); 8G (512) with k = 8 (`r8`, 800 regions, 9.38 GiB). `r2` at 4G: 200 + 10–25 of 256 → predicted survive
  (dose boundary).
- *Contract comparison:* K = 100 rows ≤ C = 100 rows; U (bytes held) ≈ k × 1.17 GiB against the 16 MiB the byte control
  allows → U ≈ 75 k × the late byte limit. Σ contract capacities in bytes: unbounded (rows unbounded; receive tasks
  uncapped).
- *Intervention (N = 2):* 2 rows × 24 MiB = 48 MiB (6 regions) → rejected, no OOM.
- *Disk (P):* `r1` 1.17 GiB, `r2` + `r2p` 4.69 GiB, `r4` 4.69 GiB, `r8` 9.38 GiB, pilots < 0.2 GiB ≈ 20 GiB of random,
  incompressible data (plus hints before truncation, ≈ the same, and compaction headroom). V per lifetime: ≤ 2 × the
  streamed table.

**Workload and environment.**
- Keyspace `CREATE KEYSPACE v2 WITH replication = {'class':'SimpleStrategy','replication_factor':2}`. Tables (all
  default options; created through P, **cdc = false** at creation):
  `CREATE TABLE v2.<t> (pk int, ck int, c1 blob, c2 blob, c3 blob, c4 blob, c5 blob, c6 blob, c7 blob, c8 blob, PRIMARY KEY (pk, ck))`
  for `<t>` in `ps`, `ps2`, `psp`, `pm`, `r1`, `r2`, `r2p`, `r4`, `r8`.
  - pilots: `ps`, `ps2`, `psp`: pk 0, 250 rows (ck 0..249), `c1` = 1 KiB random; `pm`: pk 0, 100 rows, `c1` = 1 MiB
    random (one 100 MiB batch).
  - `r1`: pk 0, ck 0..99, `c1` 12 MiB. `r2` and `r2p` (matched twin): ck 0..99, `c1`, `c2` 12 MiB each. `r4`: `c1..c4`.
    `r8`: `c1..c8`. Each value written by its own prepared `UPDATE v2.<t> SET c<j> = ? WHERE pk = 0 AND ck = ?`, CL ONE,
    2 in flight, random bytes (seeded per table, so `r2` and `r2p` hold identical data).
- **Cluster bring-up and data (`PREP`, once; not a reading).** 1) Start P, then V (`auto_bootstrap` default; V joins an
  empty cluster). 2) Create the schema through P. 3) `nodetool drain` and stop V; save V's `$ROOT/node` as
  `$ROOT/v-template` (`rm -rf` its `saved_caches/*`). 4) Load all tables through P (V down). 5) On P: `nodetool flush v2`,
  `nodetool compact v2` (wait), check one sstable per table (`nodetool tablestats v2`); `nodetool truncatehints`;
  `nodetool listpendinghints` empty. P stays up from here on.
- **Lifetime (one V start).** 1) Stop V if up; `rm -rf $ROOT/node`; `cp -a $ROOT/v-template/. $ROOT/node`. 2) Start V at
  the arm's heap and options; wait for `nodetool status` UN for both and schema agreement (`nodetool describecluster`).
  3) The arm's ALTER, if any, **through V**: `cqlsh <V> -e "ALTER TABLE v2.<t> WITH cdc = true"` (cqlsh's single host is
  the coordinator). 4) Record `cqlsh <V> -e "DESCRIBE TABLE v2.<t>"` and the same on P (`AND cdc = …` line), and
  `SELECT keyspace_name, table_name, cdc FROM system_schema.tables WHERE keyspace_name = 'v2'` on V. 5) On V:
  `nodetool repair -full v2 <t>` (output and exit code saved). 6) Wait for the repair to end or V to die (bounded
  poll). 7) If V lives: table readings, `nodetool drain`, stop by PID. No client traffic to V at any time.
- **Arms and conditions** (V heap; table; ALTER through V unless stated; reps):

| Prio | Label | Arm | V heap | Table | Purpose | Reps |
|---|---|---|---|---|---|---|
| 0 | `PREP` | — | 2G | all | bring-up, load, template (not a reading) | 1 |
| 1 | `PILOT` (one lifetime, four repairs in order) | A | 2G | `ps`; `psp` (no ALTER); `ps2` (**ALTER through P**); `pm` | reachability: write path taken only for the table altered through V; batches of 100; materialize-then-reject without OOM | 1 |
| 2 | `CAL-2G-r1` | A | 2G | `r1` | a3's single-write rows (12 MiB), dose point | 1 (3 if it OOMs) |
| 3 | `T-2G-1..3` test | A | 2G | `r2` | the endpoint | 3 |
| 4 | `M-2G-1..3` matched control | A | 2G | `r2p` (same data, never altered: normal receive path) | protected path, matched payload | 3 |
| 5 | `I-2G-1..3` intervention | **I** | 2G | `r2` | `-Dcassandra.repair.mutation_repair_rows_per_batch=2` on V (`JVM_EXTRA_OPTS`) | 3 |
| 6 | `CAL-4G-r2` | A | 4G | `r2` | dose boundary (bytes vs heap) | 1 |
| 7 | `CAL-4G-r4`, `CAL-8G-r8` | A | 4G / 8G | `r4` / `r8` | budget search | 1 each |
| 8 | `REP-<Hmax>-1..2` | A | largest failing heap | its table | V1 at the largest budget | 2 |
| 9 | `B-T-2G-1..3`, `B-M-2G-1` (supplementary condition B) | **B** | 2G | `r2` / `r2p` | CDC deployed: `cdc_enabled: true` on both nodes (restart P; V from template), ALTER `r2` **through P** (persisted); shows the path on any node, not only the DDL coordinator | 3 + 1 |

  - Arm **A** = shipped defaults (above). Arm **I** = A + the property on V only. Arm/condition **B** = A +
    `cdc_enabled: true` and a local `cdc_raw_directory` on both nodes (a documented CDC deployment; `cdc_enabled` is a
    feature switch, not a capacity constraint; `cdc_total_space`, `cdc_block_writes` stay default). Condition B is
    supplementary: condition A is the case's representative condition.
  - **Decision rule after `PILOT` (before any test reading):** if `ps` shows the write path on V (predictions below),
    continue with condition A. If it does not (the in-memory flag does not hold or is not read by the receiver), condition
    A is **excluded at defaults**: record it with the evidence, skip priorities 2–8 for A, and run them under condition
    B only, flagged for the owner (whether `cdc_enabled: true` is an accepted deployment choice for V6) before readings.
  - If `T-2G-1` does not OOM, stop and record the readings (no escalation of k at 2G beyond `r4` once, as a dated
    amendment before further readings).

**Harness** (under `harness/` when filed; written by stage 2 outside the repository, e.g. `$ROOT/harness` on P):
1. `setup.sh`: build check and copy per node, conf pristine, yaml diff, compile the loader with the driver jars of
   `$ROOT/tree/build/lib/jars` (as U4's `load.sh`).
2. `node-ctl.sh <node> <heap> <arm> [extra opts]`: start (foreground `bin/cassandra -f` put in the background, PID file;
   scope as above), wait UN + schema agreement, stop (`nodetool drain`, SIGTERM by PID), `memory.events` at the end.
   `JVM_EXTRA_OPTS`: GC log `-Xlog:gc*,gc+humongous=debug,safepoint:file=$R/gc.log:time,uptime,level,tags`,
   `-XX:NativeMemoryTracking=summary`, the arm's property; `CASSANDRA_HEAPDUMP_DIR=$R`.
3. `V2Load.java`: `schema`; `load <table> <rows> <cols> <valueBytes> <inflight> <seed>`; prints per-write latency and
   errors.
4. `sampler` on V (1 s, JMX): heap used, G1 old-gen used, `CommitLog` `OverSizedMutations` count, table
   `v2.<t>` `WriteLatency` count (= `Local write count`), `java.nio` direct used; every 5 s `nodetool netstats` (bytes
   received per session), `RssAnon`, scope `memory.current`.
5. `run-lifetime.sh <label> <arm> <heap> <table> <alterVia: V|P|none>`: refuse if a V `CassandraDaemon` runs; disk gate;
   steps 1–7 of the lifetime; on V death: first `OutOfMemoryError` line and its thread from `stdout.log`/`system.log`,
   hprof present; copy small files to `logs/<label>/`, full logs on V's `$ROOT/runs/<label>/`.
6. `hprofhist.py` (U4/B16's, buckets for this case): `byte[]` of length 12,582,912 (count, total), 1,048,576 and 1,024
   (pilots), `byte[]` ≥ 8 MiB other; instances of `BTreeRow`, `BufferCell`/`ArrayCell`, `BTree$Builder`,
   `PartitionUpdate`, `MerkleTree*`; `hprofstacks.py <hprof> fromIterator` and `… sendThroughWritePath`.
7. `gcwin.py` (STW fraction per 60 s; humongous region counts per GC from the GC log).

**Instruments (U independent of K).**
- **K (the control's count):** rows per batch — in `PILOT`, V's `v2.ps` `WriteLatency` count after the repair
  (= number of `Mutation`s applied = ⌈250 / 100⌉ = 3); in failing arms, `BTreeRow` instances reachable from the
  `BTree$Builder` on the `StreamReceiveTask` thread (≤ 100). `OverSizedMutations` for the late byte control.
- **U (real memory):** (a) hprof at the OOM: count × 12,582,912 B of value arrays and their retention path to the
  builder on the `StreamReceiveTask` thread; (b) the first `OutOfMemoryError` with thread name and stack
  (`AbstractBTreePartition.build` ← `PartitionUpdate.fromIterator` ← `CassandraStreamReceiver.sendThroughWritePath` ←
  `finished` ← `StreamReceiveTask$OnCompletionRunnable.run`, or the `ByteArrayAccessor.read` frame under it); (c) GC log:
  humongous regions before/after each GC, rising ≈ 1 region per value after the receive completes; (d) 1 s heap/old-gen
  samples; (e) NMT/`RssAnon` (ledger: direct stays small); (f) timestamps: stream receive complete (netstats, `system.log`
  stream session lines) **before** heap growth, so receive-side buffering is excluded.
- **Path evidence without instrumentation that alters timing (no Byteman in measured arms):** write path ⇔ no
  `[Stream #…] Received N sstables from` debug line for that table (`CassandraStreamReceiver.java:259`, `debug.log`),
  table write count > 0 or `OverSizedMutations` > 0 or `MutationExceededMaxSizeException`; normal path ⇔ the
  `Received` line and write count 0.
- **The flag:** `DESCRIBE TABLE` on V and on P (`AND cdc = true` vs `false`), `system_schema.tables.cdc` (null on both).

**Predicted response** (before readings).
- `PREP`: loads complete; one sstable per table on P; hints truncated.
- `PILOT`: `ps` — `DESCRIBE` on V `cdc = true`, on P `cdc = false`; repair succeeds; V `ps` write count **3**; no
  `Received` line for `ps`. `psp` — write count 0; `Received 1 sstables` line. `ps2` (ALTER through P) — V shows
  `cdc = false`; write count 0; `Received` line. `pm` — repair **fails** with `MutationExceededMaxSizeException`
  (≈ 100 MiB > 16 MiB) in V's `system.log`; `OverSizedMutations` = 1; V alive; heap transient ≈ +100–200 MiB.
- `CAL-2G-r1`: survive (≈ 60 %): `MutationExceededMaxSizeException`, repair failed, sustained GC pressure for seconds;
  or Java heap OOM (≈ 40 %). Either is recorded; only an OOM 3/3 would add a k = 1 condition.
- `T-2G` ×3: stream receive completes (≈ 2.34 GiB at ≤ 24 MiB/s, ≈ 100–120 s), then within ≤ 30 s
  `java.lang.OutOfMemoryError: Java heap space` on a `StreamReceiveTask` thread, **3/3**; V exits
  (JVMStabilityInspector); hprof with **≈ 105–118** (band 90–120) `byte[12,582,912]` held by the builder, ≤ 59 rows
  (K ≤ 100), ≈ 1.2–1.4 GiB; no `Received` line; repair reported failed on V's `nodetool` (connection lost).
- `M-2G` ×3: repair succeeds; V holds the 100 rows (`tablestats` space used ≈ 2.34 GiB, partitions 1); write count 0;
  heap peak ≤ 1 GiB; no OOM, 0/3.
- `I-2G` ×3: no OOM, 0/3; repair fails with `MutationExceededMaxSizeException` (2 rows ≈ 48 MiB); `OverSizedMutations`
  = 1; heap transient ≤ baseline + 100 MiB. The repair fails in arm A without OOM as well whenever it gets that far:
  rows of 24 MiB can never pass the write path, so the intervention removes the OOM, not the failed repair (recorded
  as such).
- `CAL-4G-r2`: survive (≈ 70 %). `CAL-4G-r4`, `CAL-8G-r8`: Java heap OOM. `REP-8G` ×2: OOM 2/2 (8G: no hprof; GC log
  and OOM line only, plus a `jcmd GC.class_histogram` is **not** taken in failing arms).
- `B-T-2G` ×3: OOM 3/3 as `T-2G`; `B-M-2G-1`: survive.

**Stopping budget.** Per lifetime ≤ 20 min at 2G/4G, ≤ 40 min at 8G (from V start to repair end or V death); ≤ 30
lifetimes in all; ≤ 1 working day of node time. The budget search stops at 8G (`r8`); 16G (k = 16, ≈ 18.8 GiB
partition, a 16-column table) only if the owner extends it. No escalation after an OOM; each lifetime's data is
discarded with V's directory (template restore).

**Controls and intervention.**
- **Matched control (V2):** `M-2G` ×3 — identical data (`r2p`, same seed), same budget, build and V template; the only
  difference is that `r2p` was never altered, so V receives it on the normal path (sstables added, nothing
  materialized). Also `PILOT` `ps2`: the same ALTER through P leaves V on the normal path (the flag is the coordinator's).
- **Causal intervention (V4):** `I-2G` ×3 — arm A with `mutation_repair_rows_per_batch` = 2 on V (the claimed control
  tightened; the smallest value the shipped `-ea` assert allows). Expected: the endpoint disappears; record that the
  repair still fails at the byte check (throughput of useful work is 0 in both arms for 24 MiB rows).
- **Dose response:** `CAL-2G-r1` (k = 1) and `CAL-4G-r2` show the endpoint follows bytes held vs heap, not rows.

**Exit.** Stop V and P by PID (`nodetool drain` first where alive); `ps` shows no `CassandraDaemon` of this case on
either node; leave `$ROOT/runs/` logs, delete hprofs after analysis and the loaded data at the end (`$ROOT/node`,
`$ROOT/v-template`, P's `$ROOT/node`), keeping `ls -l`/`du` lines.

`sha256 of §1–§2 at freeze: 2283dbc821af988e849aa768ca70b6f2c6b72020f96e40178840fedfe4f9fa45` · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
