# V1 — CQLSSTableWriter unsorted buffer (`maxSSTableSizeInMiB`, 128 MiB default): serialized-size count, two buffers live  <!-- file: cassandra/cases/maxSSTableSizeInMiB--unsorted-writer-serialized-count-two-buffers/maxSSTableSizeInMiB--unsorted-writer-serialized-count-two-buffers.md (BL1 verification; kept under ~/bl1-verify/V1/) -->

| Field | Value |
|---|---|
| Case ID | `V1` (BL1 verification case, DESIGN.md §3.4; claimed direction would be B = bypass, accounting mismatch) |
| From | BL1 claim(s) `C001` (cassandra-r3-05, replica 3), `C007` (cassandra-r2-08, replica 2), `C018` (cassandra-r1-06, replica 1) |
| Phase-1 case file | [`maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous`](../../../../capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous.md) (the claims' `:74`/`:110` check); same constraint also in `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous` (C001's `:545`), `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous` (the adjudicators' `:679`) and `writequeue_capacity-put-writequeue--autonomous` (the two-buffer hand-off) |
| System / pinned source | Cassandra 5.0.9 (`/mydata/baselines/src/cassandra`, `build.xml:36` `base.version` 5.0.9) |
| Stage 1 (design) | phase-2 OOM agent, stage 1 only (BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-17; nothing run, no node logged in to |
| Stage 2 (verify) | not run (design excluded) |
| Verdict | `design: excluded — self-limited (harm to others only, README rule 2026-12-07): the holder lives only in the bulk writer's own JVM; no Cassandra daemon code path constructs SSTableSimpleUnsortedWriter` |
| Client type | careless — an ordinary bulk-load application that leaves the builder default (128 MiB) and writes small rows; but the only process at risk is that application's own JVM (README scope rule, owner 2026-12-08) |

## Summary

- **Conclusion:** **excluded at stage 1, no design.** The claimed holder (the unsorted `CQLSSTableWriter`'s
  `TreeMap<DecoratedKey, PartitionUpdate.Builder>` buffers) is real and its 128 MiB default counts serialized bytes,
  not heap, but it exists only in the process that calls the `CQLSSTableWriter` Java API (a bulk-load or Spark
  application, or the operator's `compaction-stress` tool). No Cassandra node constructs it, so an OOM there takes
  down only the user's own process: out of scope under the "harm to others only" rule.
- **Root cause (as claimed, not tested):** `SSTableSimpleUnsortedWriter` compares a running *serialized* size with
  `maxSSTableSizeInMiB` (`:89`, `:103`, `:110`) and, at the limit, hands the full buffer to a single `DiskWriter`
  thread through a `SynchronousQueue` while a new buffer fills (`:68`, `:158-159`, `:216-223`), so up to two buffers
  of on-heap row objects, each a multiple of the counted bytes, are live at once. The source documents this
  (`CQLSSTableWriter.java:556-557`, `:576-577`; `bulk_loading.adoc:836-841`).
- **Relation to verified cases:** none. No verified Cassandra case has this holder; all verified holders are inside
  the Cassandra daemon. `CQLSSTableWriter` appears in C4 and R18 only as their offline sstable generator
  (`GenSorted`, sorted mode), not as a holder.

## 1. Candidate

**Input** (`~/bl1-verify/V1/input.md`): three BL1 claims about one constraint, "CQLSSTableWriter buffer
(withMaxSSTableSizeInMiB / withBufferSizeInMiB; 128 MiB default)".

**Claim C001** (cassandra-r3-05, replica 3; location `CQLSSTableWriter.java:556-557; :545; :739-740;
SSTableSimpleUnsortedWriter.java:101`):

> ### 5. `CQLSSTableWriter` buffer / max SSTable size (`withMaxSSTableSizeInMiB` and the deprecated `withBufferSizeInMiB`/`withBufferSizeInMB`) This sets how much data the offline SSTable writer holds in memory before writing an SSTable. The Javadoc says: "If you experience OOM while using the writer, you should lower this value" (the default of 128 MiB assumes a 1 GiB heap). - Documented at `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557` and `:576-577` - Set at `CQLSSTableWriter.java:545`, defaulted at `:679` - **Used at** `CQLSSTableWriter.java:739-740`, where it is passed to `SSTableSimpleWriter` / `SSTableSimpleUnsortedWriter`. `SSTableSimpleUnsortedWriter.java:101` notes that the buffer size exists mainly to avoid OOM.

**Claim C007** (cassandra-r2-08, replica 2; location `CQLSSTableWriter.java:556-557;
SSTableSimpleUnsortedWriter.java:74`):

> **8. `CQLSSTableWriter.Builder.withMaxSSTableSizeInMiB` / `withBufferSizeInMiB`**: default 128 MiB. The docs say: "If you experience OOM while using the writer, you should lower this value." - Documented: `src/java/org/apache/cassandra/io/sstable/CQLSSTableWriter.java:556-557`, `:576-577` - Used: `src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java:74`, checked at `:110`. The comment at `:101` notes the size count is approximate, so actual heap use can be higher than the setting.

**Claim C018** (cassandra-r1-06, replica 1; location `io/sstable/CQLSSTableWriter.java:556-557;
io/sstable/SSTableSimpleUnsortedWriter.java:74`):

> **`CQLSSTableWriter` buffer / max SSTable size** (`withMaxSSTableSizeInMiB`, `withBufferSizeInMiB`). The docs say the 128 MiB default suits a 1 GiB heap: "If you experience OOM … lower this value." | Documented at `io/sstable/CQLSSTableWriter.java:556-557` and `:576-577`. Enforced at `io/sstable/SSTableSimpleUnsortedWriter.java:74` and `:110` (the size is estimated loosely, see the comment at `:98-102`)

**Adjudicators** (the same two paths for all three claims, both ruled P):

- a1: "CQLSSTableWriter.java:679 defaults the unsorted writer buffer to 128 MiB; SSTableSimpleUnsortedWriter.java:96-102
  counts only serialized row size (comment: heap use is 'a lot more'), :110 syncs past it and :158-159 hands the full
  buffer to the DiskWriter (:216-223, which rebuilds each PartitionUpdate) while a new buffer fills, so heap exceeds
  128 MiB at the default."
- a2: "Builder default 128 MiB (CQLSSTableWriter.java:395, :679) caps serialized bytes only:
  SSTableSimpleUnsortedWriter.java:98-103 counts serialized row size (comment: in-memory size is much larger), :110
  syncs only past it, and :152-161/:214-223 hand the full buffer to DiskWriter while a new one fills, so two buffers of
  on-heap PartitionUpdate.Builder objects (several times the counted bytes) are live at once in the writer's (offline
  tool) JVM."

Note a2's own wording: "in the writer's (offline tool) JVM". C001 also calls it "the offline SSTable writer".

**Phase-1 case and stage 4.** The constraint has four phase-1 case files (header row). Their stage-4 results
(`capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/`):

- `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib--autonomous.md` (Jingsong, 2026-11-25):
  **weak true positive**, direction caps. The writer's live heap follows the cap, ≈ 2 × B + ≈ 6 MiB (C128 default:
  peak 257.1 MiB above baseline, sawtooth, flat in rows written); with no binding cap it grows to ≈ 1 GiB. OOM sweep
  of the writer JVM at the default: `-Xmx256m` OOM, `384m`, `512m`, `768m` complete. The C128 output then loaded into
  a node with `sstableloader` with no fault. Workload: 18,000 partitions, ≈ 1 GB (≈ 60 KB rows).
- `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size--autonomous.md`: true positive (caps), unit "Confirmed — caps
  (bypass recorded)" (the delete-only path, OC-598).
- `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes--autonomous.md`: undetermined (caps).
- `writequeue_capacity-put-writequeue--autonomous.md`: weak true positive; the hand-off stops intake at two buffers.

That case file's A1 already records: "A running Cassandra node never constructs this writer".

**Phase-1 OOM candidate rows with this holder** (`stage5-oom-clue-find/phase1-oom-candidates.md`, all `open` on
2026-12-17, not changed here): OC-597, OC-600, OC-601, OC-603, OC-605, OC-608, OC-610, OC-611, OC-639, OC-640,
OC-645, OC-647 (the unsorted buffer, insert path), OC-598, OC-606, OC-637, OC-638, OC-641, OC-644 (the delete path),
OC-599, OC-602, OC-604, OC-607, OC-609, OC-612 (the sorted writer's current partition), OC-648 (failed DiskWriter).
Several say "in the client/bulk-load JVM".

**Relation to verified cases** (rows with `set` = `R`, `system` = `cassandra` in
`paper/baselines/reference-2026-12-17.csv`, 55 rows). None of them names `CQLSSTableWriter`,
`SSTableSimpleUnsortedWriter` or `SSTableSimpleWriter` as a holder or in its entry location. Every verified holder is
inside the Cassandra daemon (internode and native queues, memtables, caches, read paths, commit-log replay, index
summaries, compaction, repair). `CQLSSTableWriter` appears in three index-summary case files (C4, R18 and its
parked-load variant) and in `stage3b-client-trigger/C4.md:35` only as the harness's offline sstable generator
(`GenSorted`, sorted mode). There it is a tool, not the holder ("offline sstable generation is not a client
interface"). So the claimed holder is **new** relative to the verified set. Because the claim is excluded (§2), it
needs no isolation design.

**JIRA prior art** (read only, REST API `https://issues.apache.org/jira/rest/api/2/search`, snapshot 2026-12-17, ≥ 3 s
between requests; nothing posted):

| JQL | Hits |
|---|---|
| `project = CASSANDRA AND text ~ "CQLSSTableWriter" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 4 |
| `project = CASSANDRA AND text ~ "SSTableSimpleUnsortedWriter"` | 45 |
| `project = CASSANDRA AND text ~ "CQLSSTableWriter" AND text ~ "buffer size"` | 13 |

| Issue | What | State | Match |
|---|---|---|---|
| CASSANDRA-7271 | "Bulk data loading in Cassandra causing OOM" with `SSTableSimpleUnsortedWriter`; reply (J. Ellis): "the Unsorted writer has to buffer everything in memory until you are done, to sort it. Write less rows at a time, or use the Sorted writer instead." | Resolved, Not A Problem (2014) | partial (OOM in this writer's own JVM, no root cause): by design |
| CASSANDRA-7360 | `CQLSSTableWriter` consumes all memory when one partition key repeats, because `sync()` was never reached | Resolved, Fixed 2.0.11 | related: same holder, different trigger (no size check per row), fixed long before 5.0.9 |
| CASSANDRA-13446 | `CQLSSTableWriter` takes 100% CPU when buffer > 64 MB | Open | related: CPU, not memory |
| CASSANDRA-19334 | [Analytics] removes the unsorted writer from the Spark bulk writer: "the sorted sstable writer does not need to buffer data, its size estimation is more accurate" | Resolved, Fixed (Analytics) | related: the main bulk-writer user moved off this holder |

Verdict: **documented, by design**. The Javadoc (`CQLSSTableWriter.java:556-557`, `:576-577`: "The default is 128MiB,
which should be reasonable for a 1GiB heap. If you experience OOM while using the writer, you should lower this value.")
and `doc/modules/cassandra/pages/managing/operating/bulk_loading.adoc:836-841` ("The default is 128MB, which should be
reasonable for a 1GB heap. If OutOfMemory exception gets generated while using the SSTable writer, should lower this
value.") warn about it. CASSANDRA-7271 closed the matching OOM report as Not A Problem.

## 2. Design solution (stage 1; frozen)

**Not designed: excluded by the protocol's own scope rules.** Evidence follows. Stage 2 has nothing to run.

**E1. The holder exists only in the writer's own process. No Cassandra daemon path builds it.**

- `CQLSSTableWriter` is a client library class. Its static initializer puts the JVM in client mode,
  `DatabaseDescriptor.clientInitialization(false)` (`CQLSSTableWriter.java:134`). The class Javadoc shows it used from
  an application's `main` to write sstables into a local directory (`:90-126`). The docs describe it as "a Java API for
  generating SSTables from input data … Subsequently, either `sstableloader` or `nodetool import` is used to bulk load
  the SSTables" (`bulk_loading.adoc:641-643`).
- The only construction of the claimed holder in `src/java` is `CQLSSTableWriter.java:740`
  (`new SSTableSimpleUnsortedWriter(...)`). A grep of `src/java` for `CQLSSTableWriter|SSTableSimple` matches only the
  writer classes themselves (`CQLSSTableWriter`, `AbstractSSTableSimpleWriter`, `SSTableSimpleWriter`,
  `SSTableSimpleUnsortedWriter`) and unrelated `SSTableSimpleIterator`/`SSTableSimpleScanner` read classes
  (`SSTableReader`, `CassandraStreamReader`, `SSTableIdentityIterator`). No daemon, CQL statement, streaming, import,
  nodetool or virtual-table path constructs a `CQLSSTableWriter` or an `SSTableSimpleUnsortedWriter`.
- The other constructor is the stress tool's copy (`tools/stress/src/org/apache/cassandra/io/sstable/StressCQLSSTableWriter.java:590`,
  its own 128 MiB default at `:367`). It is used by `CompactionStress` (`tools/stress/.../CompactionStress.java:320`),
  started by the operator's offline benchmark `tools/bin/compaction-stress:43`. That is again its own process, and only
  an admin runs it.
- The unit test `CQLSSTableWriterDaemonTest` (`test/unit/.../CQLSSTableWriterDaemonTest.java:34-38`) runs the writer after `daemonInitialization()` and `initServer()` in the test JVM. It is
  not a server code path.
- The holder's buffers, and the `PartitionUpdate`s that `DiskWriter` rebuilds from them
  (`SSTableSimpleUnsortedWriter.java:216-223`), are on the heap of the JVM that called `addRow`. An OOM there kills
  that application (or that Spark executor) and no Cassandra node.

**E2. That is out of scope.** README scope rule "harm to others only" (owner, 2026-12-07; `README.md:84-88`): "An OOM
that takes down only the attacker's own resources (… its own client or session) is not a positive: the endpoint must be
a shared daemon or node … or other users' work. Stage 1 skips such rows as `skipped: small (self-limited: …)`." The
playbook's stage-1 skip list names the same reason (`oom-agent-playbook.md:39-40`). Precedent: the owner-approved
HBase triage of 2026-12-08 skipped every client-library holder this way, for example `skipped: small (self-limited:
the client's own JVM; HTableMultiplexer queues)` and `… AsyncBufferedMutator in-flight batches`. A careless client is
judged by the same rule: the client type changes who sends the input, not whose process holds the memory.

**E3. Supporting context (not the reason for the exclusion).**

- The buffers are bounded at two per writer. `writeQueue` is `newBlockingQueue(0)` (`SSTableSimpleUnsortedWriter.java:68`),
  which is a `SynchronousQueue` (`utils/concurrent/BlockingQueues.java:45`). `put` (`:163-178`) waits in
  `offer(…, 1 s)` until the single `DiskWriter` takes the previous buffer. So at most one buffer fills while one is
  written: 2 × 128 MiB counted, times the heap-to-serialized ratio of the row shape.
- Phase-1 stage 4 measured this in the writer JVM at the default, with ≈ 60 KB rows: ≈ 2 × B + 6 MiB = 257 MiB live.
  The writer OOMed only at `-Xmx256m`, below the protocol's 512 MiB minimum (V7), and completed at 512 and 768 MiB.
  A small-cell row shape could raise the ratio, and then a 1 GiB writer heap could fail. That would still be the
  writer's own JVM (E1), and the Javadoc already tells the user to lower the value then.
- The sstables the writer produces reach a node only through `sstableloader` / `nodetool import`. Any node-side
  memory there is a different holder (streaming or import of finished sstables). None of the three claims or the
  adjudicators describes such a holder. Stage 4 loaded the default-sized output into a node without a fault. Per the
  brief, no design is stretched to cover a mechanism the claim does not make.

**E4. If the scope rule changed.** If the owner ever admitted client-library holders, this would be a bypass
(accounting mismatch: the counter K counts serialized bytes, U is the on-heap `BTreeRow`/`Cell`/`ByteBuffer` objects
of two live buffers). It would be designed from the stage-4 harness (`BufferCapProbe`), with a small-cell row shape,
the default builder, and the writer JVM at 512 MiB, 1 GiB and 2 GiB. Matched control: the same rows through the sorted
writer. Intervention: `withMaxSSTableSizeInMiB` lowered in the intervention arm only. That is not done here.

**Configuration and budget audit (for the record).** Constraint `maxSSTableSizeInMiB`, a Java builder option (not
`cassandra.yaml`, not `-D`, not JMX). Default 128 MiB for the unsorted writer (`CQLSSTableWriter.java:395`, `:679`),
no limit (`-1`) for the sorted writer. The Cassandra node's own budget is not involved: the holder never enters a node.

`sha256 of §1–§2 at freeze: ed0d3d0e009455fed189900fad980a14f2108b6a55cb5c154977043690f11ef4` · computed with `awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum` · amendments after the freeze: dated, with reason, below this line.

## 3. Runs (stage 2)

pending (no runs: design excluded at stage 1)

## 4. Conclusion (stage 2)

pending (design excluded at stage 1: `design: excluded — self-limited`)
