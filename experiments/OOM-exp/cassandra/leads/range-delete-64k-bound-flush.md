> **Private — do not put into any public report.**

# Lead: a range-delete bound over 65,535 B breaks the table's flush and the node's restart (Cassandra 5.0.9), 2026-12-12

Checked by reading code and running read-only JIRA and lists.apache.org searches only. Nothing was run and nothing was posted.

> **Update 2026-12-12 — confirm run done (pc82, official 5.0.9 binary, design frozen sha256 `708213946ea9c878…`, no
> amendment; files in [`range-delete-confirm/`](range-delete-confirm/README.md)). Every prediction held:** a role with
> only `MODIFY` (SELECT refused) sent the 65,536-B range delete → accepted, no warning; `nodetool flush` → the
> `StatsMetadataSerializer:444` assertion, node up, data readable, other tables and later flushes fine; the same value
> as an INSERT clustering is rejected; after drain, **restart 1 and restart 2 both exit 3** in
> `CommitLogReplayer.blockForWrites:272` with the same assertion (the restart failure is now observed, not inferred).
> Controls `UPGRADING` and `NONE`: flush (`oa`) and restart succeed, nothing lost. Ways out: switch to `UPGRADING`
> (starts, no loss; one-way upgrade step) or move the commit log aside (starts, the unflushed writes are lost). Each
> failed restart adds 2 sparse commit-log segments. Caveat (c) and (b) in §5 still apply; caveat (a) is resolved.
> Channel: still the owner's call (§5 recommends security@ now that the restart test is met).
`SRC` = `systems/cassandra/source/src/java/org/apache/cassandra/` (the pinned 5.0.9 tree, `build.xml:36`).
Source of the lead: [`../stage3b-client-trigger/B16.md`](../stage3b-client-trigger/B16.md), claim table row
"Clustering bound" and deviation 2, with the logs in
[`../stage3b-client-trigger/logs/B16/LOAD-try1/`](../stage3b-client-trigger/logs/B16/LOAD-try1/).

**Verdict: a real bug, and a variant of a known one; it is a security@ candidate by the restart test.** A role with only
`MODIFY` on one table with a `text`/`blob` clustering column (granted `SELECT` too in our run, but the delete does not
need it) can send one range `DELETE` whose bound is 65,536 B. The write is accepted. Under 5.0's shipped
`storage_compatibility_mode: CASSANDRA_4`, the table's next flush fails on an assertion, and by code reading every later
restart of each replica fails during commit-log replay. Our logs show the accepted write and the failed flush. The
restart failure is **inferred from code**, though upstream reported that exact restart failure in 2016 for the INSERT
form (CASSANDRA-11882/11943). That INSERT form was fixed by checking the row clustering. The range-delete slice path never
got that check, and we found no public issue about it. Recommendation in §5.

## 0. What our files show (observed)

- Setup: `PasswordAuthenticator` + `CassandraAuthorizer` (`LOAD-try1/yaml.diff`). Table `b16.m (pk int, ck text, v int,
  PRIMARY KEY (pk, ck))`. Role `attacker`, not a superuser, holding only `SELECT` + `MODIFY` on `b16.t` and `b16.m`
  (`LOAD-try1/load-data.out`).
- Statement (`logs/B16/harness/B16Load.java:258-261`): prepared
  `DELETE FROM b16.m WHERE pk = 7 AND ck >= ? AND ck <= ?` with bounds `big(n)+"a"` / `big(n)+"b"`, n = 65,534 and 65,535.
  `authcheck.txt` shows `range delete bound 65535 B -> OK` and `range delete bound 65536 B -> OK`. There was no error
  or warning to the client.
- The next flush of `b16.m` was the drain at shutdown. It failed on `MemtablePostFlush:1`
  (`LOAD-try1/flush-error-excerpt.txt`) with `java.lang.AssertionError: Attempted serializing to buffer exceeded maximum
  of 65535 bytes: 65536` at `ByteBufferUtil.writeWithShortLength:366` ← `StatsMetadata$StatsMetadataSerializer.serialize:444`
  ← `MetadataSerializer.serialize:104` ← `StatsComponent.save:116` ← `SSTableWriter$TransactionalProxy.doPrepare:387` ← …
  ← `ColumnFamilyStore$Flush.flushMemtable:1334`. It was logged through `JVMStabilityInspector.java:70` (the
  uncaught-exception logger). Then came `StorageService.java:5934` "Caught exception while waiting for memtable flushes
  during shutdown hook", and (per B16.md) "Failed to force-recycle all segments; at least one segment is still in use
  with dirty CFs". The SSTables were written in `nb` format (`load-data.out` listing).
- **Not observed:** the node after the failure while it was still running (the failure came at shutdown), and a restart
  on that data. The would-be template was deleted and LOAD was redone without the check (B16.md, deviation 2). Everything
  below about the live node and the restart is **inferred from code**.

## 1. Write path: why a 65,536-B range bound passes and an INSERT does not

- The limit check exists: `ClusteringPrefix.validate()` throws `InvalidRequestException("Key length of %d is longer than
  maximum of 65535")` for any component over `MAX_UNSIGNED_SHORT`, or a sum over it (`SRC/db/ClusteringPrefix.java:273-288`;
  `FBUtilities.java:158`).
- **Row path (INSERT, UPDATE, single-row DELETE):** `ModificationStatement.addUpdates` builds the clusterings and calls
  `clustering.validate()` on each before `addUpdateForKey` (`SRC/cql3/statements/ModificationStatement.java:792-816`,
  check at **:815**). An INSERT of the same 65,536-B `ck` value is therefore **rejected** with `Key length of 65536 is
  longer than maximum of 65535` (inferred from code; not run). This check is the CASSANDRA-11882 fix (§4).
- **Slice path (range DELETE):** `if (hasSlices())` → `createSlices(options)` → `restrictions.getClusteringColumnsBounds`
  → `clusteringColumnsRestrictions.boundsAsClustering` (`ModificationStatement.java:762-789`, `:823-829`;
  `SRC/cql3/restrictions/StatementRestrictions.java:952-955`). Only the partition key is validated
  (`Validation.validateKey`, `:781`). The bounds are never validated. `DeleteStatement.addUpdateForKey(…, Slice, …)`
  adds `params.makeRangeTombstone(slice)` directly (`SRC/cql3/statements/DeleteStatement.java:114-123`;
  `SRC/cql3/UpdateParameters.java:224`). `grep` finds no length check in `ClusteringColumnRestrictions`, `MultiCBuilder`,
  `Slice` or `ClusteringBound*`.
- The rest of the write path has no 16-bit length either. The commit log, the messaging service and the Data/Index files
  serialize clustering values with vint lengths (`ClusteringPrefix.Serializer.serializeValuesWithoutSize`,
  `ClusteringPrefix.java:455-477` → `AbstractType.writeValue`). So the mutation is logged, replicated to every replica
  and applied to the memtable. Reads from the memtable work.
- `B16.md` cites `ClusteringPrefix.java:278-287` as the "≤ 65,535 B" bound. That is the row-path check. It does not apply
  to range-delete bounds.

## 2. Flush: where it asserts, and what happens to the node

**The assertion.** `ByteBufferUtil.writeWithShortLength` asserts `length <= 65535` (`SRC/utils/ByteBufferUtil.java:362-368`).
Assertions are on in the shipped JVM options (`conf/jvm-server.options:109` `-ea`). `StatsMetadataSerializer.serialize`
writes the **legacy** min/max clustering components with short lengths when `version.hasLegacyMinMax()`
(`SRC/io/sstable/metadata/StatsMetadata.java:428-446`, the min at :436 and the max at **:444**, the frame in our stack).
- `hasLegacyMinMax` is true for `m*`/`n*` versions (`SRC/io/sstable/format/big/BigFormat.java:398`). The current write
  version is `nb` when `storage_compatibility_mode` is before 5, otherwise `oa` (`BigFormat.java:343`). The shipped
  `conf/cassandra.yaml:2320` has `CASSANDRA_4`, so a 5.0.9 node at defaults writes `nb` and hits this branch.
  `conf/cassandra_latest.yaml:2279` has `NONE`, and `UPGRADING` also gives `oa`
  (`SRC/utils/StorageCompatibilityMode.java:36-50, 69-72`). `oa` writes the covered slice with the vint
  `Slice.serializer` (`StatsMetadata.java:515-523`) and, by code, does not hit this assertion. BTI is not allowed in
  `CASSANDRA_4` (`StorageCompatibilityMode.java:74-80`).
- **Condition (inferred):** only the sstable's min and max clustering are written (`MetadataCollector.java:302-350`, fed
  by range markers at `SRC/io/sstable/format/SortedTableWriter.java:223`). So the oversized bound must become the extreme
  of the flushed memtable. The attacker controls this easily: for example, the upper bound of a closed range made of
  bytes that sort above every other value (`0xFF…` for `blob`, U+10FFFF repeated for `text`), on any partition of the
  table. An open-ended range by someone else (TOP/BOTTOM bound) in the same memtable would cancel it on that side.

**What happens after a failed flush (5.0.9, by code):**
- **No restart, no kill.** `Flush.run` catches the throwable, calls `JVMStabilityInspector.inspectThrowable(t)` and
  stores `flushFailure` (`SRC/db/ColumnFamilyStore.java:1258-1264`). The inspector acts only on OOM, on
  `FSError`/`CorruptSSTableException` (through `disk_failure_policy`), and on "Too many open files"
  (`SRC/utils/JVMStabilityInspector.java:104-175`). An `AssertionError` is just logged. `disk_failure_policy` and
  `commit_failure_policy` are not involved. The partial SSTable is aborted (`ColumnFamilyStore.java:1340-1346`).
- **The memtable stays and its memory stays.** Before the write, the memtable was moved from live to flushing
  (`:1246`; `SRC/db/lifecycle/View.java:330-342`). On failure, neither `replaceFlushed` nor `reclaim` runs (`:1379-1380`
  only on success), so `memtable.discard()` → `allocator.setDiscarded()` (`:1401`; `AbstractAllocatorMemtable.java:168-172`)
  never runs. The data stays readable from `flushingMemtables`. Its bytes stay allocated in the node-wide memtable pool,
  marked "reclaiming" (`MemtableAllocator.java:129-154`).
- **The commit log is pinned, not unbounded.** `PostFlush` skips `discardCompletedSegments` when `flushFailure != null`
  (`ColumnFamilyStore.java:1148-1161`). Segments are freed only when every table's dirty interval is covered by clean
  intervals (`SRC/db/commitlog/CommitLogSegment.java:555-617`). So every segment that the failed memtable's range touches
  stays for good. Later flushes of the same table and of other tables still run: the post-flush executor survives the
  thrown exception, and each later `PostFlush` marks only its own range clean (`CommitLog.java:353-383`). If pinned
  segments exceed `commitlog_total_space` (8192 MiB or ¼ of the volume, `conf/cassandra.yaml:883`), `maybeFlushToReclaim`
  keeps forcing flushes of the tables dirty in the oldest segments (`AbstractCommitLogSegmentManager.java:246-263, 458-496`).
  Those flushes do not free the pinned range. The drain's "Failed to force-recycle…" line (`:392`) is this state.
- **Repeated attack (inferred, untested escalation):** each memtable that holds such a bound pins its whole size, other
  users' writes to that table included, both in heap and in the commit log. `SubAllocator.allocate` blocks writers when
  `allocated + size > limit` (`MemtableAllocator.java:169-196`; `MemtablePool.java` `tryAllocate`). The pool limit is
  `memtable_heap_space`, ¼ heap by default. Pinned bytes never leave `allocated`, so a role that fills its table and
  adds one bad bound per memtable could, after a few cycles, stall writes to **every** table on the node. Not measured.
- **Restart (inferred; matches CASSANDRA-11943's 2016 stack):** on startup `CassandraDaemon.setup` calls
  `CommitLog.recoverSegmentsOnDisk()` (`SRC/service/CassandraDaemon.java:343-350`, which catches only `IOException`). Replay
  re-applies the range tombstone, then `CommitLogReplayer.blockForWrites` flushes the replayed keyspaces with
  `FlushReason.STARTUP` and waits (`SRC/db/commitlog/CommitLogReplayer.java:244-272`). The same assertion fails, the
  future throws, and `activate` ends in `exitOrFail(3, "Exception encountered during startup")`
  (`CassandraDaemon.java:746-759`). `handleReplayedSegment` is never reached (`CommitLog.java:207-214`), so the
  segments stay and **every restart fails the same way**. A clean drain does not help (our log: the drain flush failed and
  the segment stayed dirty). This holds on every replica of the partition, because the mutation is replicated and hinted
  normally.
- **Operator ways out (code, untested):** remove or move the pinned commit-log segments, losing that table's unflushed
  writes (or every table's, after a crash rather than a drain). Or restrict replay with `COMMIT_LOG_REPLAY_LIST`
  (`CommitLogReplayer.java:393-399`), which also loses the table's writes. Or restart in `UPGRADING`/`NONE` so `oa` is
  written. That is a one-way cluster upgrade step (`conf/cassandra.yaml:2304-2320`). `COMMITLOG_IGNORE_REPLAY_ERRORS`
  covers read errors in replay, not a flush failure.

## 3. Upstream heads (anonymous raw.githubusercontent.com reads, 2026-12-12; no clone)

- **`cassandra-5.0`** (head `cc47288b8e`, 2026-12-10): `ModificationStatement.java` and `StatsMetadata.java` are
  **byte-identical** to 5.0.9. `ColumnFamilyStore` has the same failure handling (`flushFailure` at :1128-1161, :1263-1264),
  `BigFormat.java:311` gives the same `nb`/`oa` rule, and `cassandra.yaml:2346` still ships `CASSANDRA_4`. **Unchanged.**
- **`trunk`** (head `26a9163897`, 2026-12-11): the slice path still has no bound check (`hasSlices()` branch
  :1175-1200; the row path's `clustering.validate()` is at :1236). The legacy short-length writer is still there
  (`StatsMetadata.java:426-444`), but trunk ships `storage_compatibility_mode: NONE` (`cassandra.yaml:2914`) and writes
  `oa`/`pa` (`BigFormat.java:404-405`). So the flush assertion should not fire at trunk defaults. The missing validation
  is still there, latent. The trunk `cassandra-5.0`-mode case was not checked.
- **`cassandra-4.1`** (for reach): the same gap. `validateClustering` runs only on the row path
  (`ModificationStatement.java:798, 806`), and `StatsMetadata.java:327, 330` uses `writeWithShortLength`. So 4.x at
  defaults is very likely affected too (inferred).

## 4. JIRA and mailing lists

JIRA REST search, `project = CASSANDRA`, anonymous, requests ≥ 3 s apart (17 queries, log below). Lists: lists.apache.org
`stats.lua` on `dev@`/`user@cassandra.apache.org`, all dates.

| Issue | Status / fix | Match |
|---|---|---|
| CASSANDRA-11882 "Clustering Key with ByteBuffer size > 64k throws Assertion Error" | Resolved Fixed 2.1.15 / 2.2.7 / 3.0.8 / 3.8 | **partial (same mechanism, other statement).** The comments (2016-05-31) report that an INSERT with a > 64K clustering is accepted, then the flush fails in `StatsMetadata` and "if C* restarts this way, it will never succeed in starting up (I had to delete the commitlogs folder)". Fix: validate clustering values on INSERT/SELECT. It did not cover range-delete slice bounds. |
| CASSANDRA-11943 "Allow value > 64K for clustering columns" | **Open**, fix 7.x | **partial.** The follow-up: the 64K limit exists only because the legacy stats min/max use short lengths. Its description shows the restart failure in `CommitLogReplayer.blockForWrites` → `StatsMetadata`. The INSERT form only. |
| CASSANDRA-18134 "Improve handling of min/max clustering in sstable" | Resolved Fixed 5.0-alpha1 | related: added the covered slice (vint) to the stats. The legacy min/max are kept until `oa`, which is why `CASSANDRA_4` mode still has the limit. |
| CASSANDRA-21620 "Stats metadata over-sizes the legacy minimum and maximum clustering values" | Patch Available, 6.0.x / 7.x | related only (a size-accounting mismatch in the same serializer; no length limit) |
| CASSANDRA-14401 "Attempted serializing to buffer exceeded maximum of 65535 bytes" | Open | related only (a `RowFilter` custom-index expression on the messaging path, 3.11) |
| CASSANDRA-3057, 8280, 6521, 10374, 21763, 19270 | various | related only (other 64K short-length sites) |

No issue mentions a range delete, range tombstone or slice bound over 64K. Queries with "range tombstone"/"range delete"
plus 65535 or 64k returned 0 hits. The lists had no relevant thread ("exceeded maximum of 65535", "range tombstone
65535": 0 hits on dev@ and user@). Private security JIRAs cannot be seen from here.

**Status: unreported variant of a known, partly fixed issue.** The failure mode is documented (CASSANDRA-11882 comments,
CASSANDRA-11943, open). The fix's validation is incomplete for range-delete bounds, and 5.0.9 at shipped defaults is
still exposed.

## 5. Recommendation

**security@cassandra.apache.org candidate after a short confirm run; otherwise a second-wave public JIRA
(linked to CASSANDRA-11882/11943).** Reasons, applying the rule conservatively:
- **Privilege:** `MODIFY` on one table with a variable-length clustering column (`text`, `blob`, `varchar`, …). This is the
  common application shape. No DDL and no `SELECT` needed. Authentication on. Under the shipped `AllowAllAuthenticator`,
  any client.
- **Effect:** one statement makes the table's flushes fail (data pinned in heap and commit log, node up). By code, it
  then makes **every restart** of every replica of that partition fail until an operator deletes commit-log data or
  changes `storage_compatibility_mode`. That passes the "wedge or crash that survives restart" test, and that is why
  this is the private route.
- **Caveats to state:** (a) the restart failure is from code plus upstream's 2016 report, not our run; (b) only
  `CASSANDRA_4` mode (5.0 default yaml, and 4.x) is affected. `NONE`/`UPGRADING` and trunk defaults are not; (c) the
  mechanism is publicly known since 2016 for INSERT, so the PMC may treat it as a plain bug; (d) the node-wide write
  stall from repeated pinning is a further inference.
- **Confirm run before reporting (≈ 15 min, one node, our B16 kit with `B16_BOUNDCHECK=1`):** (1) attacker role writes
  the 65,536-B range delete; `nodetool flush b16 m` → expect the assertion, `nodetool tablestats` memtable still
  present, commit-log segment count stable but pinned; (2) control: the same INSERT → `Key length of 65536 …`
  rejection; (3) `nodetool drain`, restart → expect `Exception encountered during startup` from
  `CommitLogReplayer.blockForWrites` and exit code 3; restart again to show it repeats; (4) control arm with
  `storage_compatibility_mode: UPGRADING`/`NONE` → flush and restart succeed. Leave nothing running; delete the node data.
- Suggested fix to report: call `validate()` on slice bounds in `ModificationStatement.createSlices` (as in the row
  path), and/or skip or truncate legacy min/max components over 65,535 B in `StatsMetadataSerializer` rather than
  asserting.

## JIRA / lists query log (2026-12-12)

| # | Query (`project = CASSANDRA AND …`) | Hits |
|---|---|---|
| 1 | `text ~ "\"exceeded maximum of 65535\""` | 2 (14401, 11943) |
| 2 | `text ~ "\"Attempted serializing to buffer exceeded maximum\""` | 2 (14401, 11943) |
| 3 | `text ~ "writeWithShortLength"` | 20 (incl. 11882, 11943, 14401, 21620, 3057, 8280, 6521) |
| 4 | `text ~ "\"range tombstone\"" AND text ~ "65535"` | 0 |
| 5 | `text ~ "\"range delete\"" AND text ~ "65535"` | 0 |
| 6 | `text ~ "clustering" AND text ~ "65535" AND text ~ "flush"` | 3 (11943, 21134, 18504) |
| 7 | `text ~ "\"Key length of\"" AND text ~ "clustering"` | 4 (19270, 6574, 5761, 5158) |
| 8 | `text ~ "StatsMetadata" AND text ~ "AssertionError"` | 7 (incl. 11882, 11943, 7593) |
| 9 | `text ~ "\"clustering\"" AND text ~ "\"64k\"" AND text ~ "delete"` | 7 (incl. 11882) |
| 10 | `text ~ "slice bound" AND text ~ "validate" AND text ~ "length"` | 14 (none on point) |
| 11 | `text ~ "\"MAX_UNSIGNED_SHORT\""` | 7 (incl. 10374, 21763) |
| 12 | `text ~ "\"range tombstone\"" AND text ~ "64k"` | 0 |
| 13 | `text ~ "delete" AND text ~ "slice" AND text ~ "\"Key length\""` | 1 (4687, unrelated) |
| 14 | `text ~ "\"clustering\"" AND text ~ "\"64K\"" AND text ~ "\"commit log\"" AND text ~ "replay"` | 1 (11882) |
| 15 | `summary ~ "clustering" AND summary ~ "64k"` | 2 (11943, 11882) |
| 16 | `text ~ "\"range deletion\"" AND text ~ "AssertionError" AND text ~ "flush"` | 1 (13299, unrelated) |
| 17 | `text ~ "\"min/max clustering\"" AND created >= 2022-01-01` | 2 (18134, 21711) |
| 18 | `text ~ "\"Key length of\"" AND created >= 2019-01-01` | 1 (19270) |
| L1–L4 | lists.apache.org dev@/user@: "exceeded maximum of 65535", "range tombstone 65535", "writeWithShortLength", "clustering 64k flush" | 0/0, 0/0, 0/2 (2014 "assertion error on joining"), 12/0 (2015 "March 2015 QA retrospective" thread; not on point) |
