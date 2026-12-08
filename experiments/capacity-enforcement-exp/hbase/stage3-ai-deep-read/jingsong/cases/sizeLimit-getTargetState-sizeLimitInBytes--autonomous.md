# sizeLimit — verification solution  <!-- file: cases/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`SpaceQuotaSnapshot.java:134`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaSnapshot.java#L134) (`this.limit = limit;` in the constructor `SpaceQuotaSnapshot(SpaceQuotaStatus, long usage, long limit)`; this is an assignment, not an if statement). Main enforcement point used for naming: the observance check `sum <= sizeLimitInBytes` in `TableQuotaSnapshotStore.getTargetState`, [`TableQuotaSnapshotStore.java:105`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java#L105), whose result is the snapshot built with this `limit` (line 108). Secondary check that reads the stored field back: [`DefaultViolationPolicyEnforcement.java:72`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DefaultViolationPolicyEnforcement.java#L72) (bulk loads). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The space-quota limit is compared on the Master against the sum of the table's HFile bytes; once exceeded, RegionServers reject Puts, Appends, Increments and bulk loads (or disable the table), so the table's on-disk HFile bytes stop growing. It is a soft cap: it overshoots by what is written during the detection lag (chore periods), and it does not count memstore, WAL or HDFS replicas. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `sizeLimit`, the byte limit of a FileSystem *space quota* on a table (or namespace). It
  is not a configuration key: it is a per-table (per-namespace) quota value set at runtime through
  the Admin API or the shell, stored in the `hbase:quota` system table.
- **Kind:** runtime-set limit; first declared as the parameter `long sizeLimit` of the public API
  `QuotaSettingsFactory.limitTableSpace(TableName, long sizeLimit, SpaceViolationPolicy)`,
  [`QuotaSettingsFactory.java:534`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaSettingsFactory.java#L534)
  (namespace variant `limitNamespaceSpace`, `QuotaSettingsFactory.java:558`). Path of the value:
  `SpaceLimitSettings(TableName, long sizeLimit, …)` (`SpaceLimitSettings.java:40-43`) validates
  `sizeLimit >= 0` (`SpaceLimitSettings.java:231-232`) and stores it in the protobuf field
  `SpaceQuota.soft_limit` (`SpaceLimitSettings.java:88-90`; declared
  `hbase-protocol-shaded/src/main/protobuf/Quota.proto:108`, "The limit of bytes for this quota").
  The Master reads it back as `spaceQuota.getSoftLimit()` into `sizeLimitInBytes`
  (`TableQuotaSnapshotStore.java:97`; namespace: `NamespaceQuotaSnapshotStore.java:84`) and stores it
  in the snapshot field `limit` (`SpaceQuotaSnapshot.java:134`, the given line).
- **No `*-default.xml` entry, no default:** without a quota there is no limit (the "no snapshot"
  singleton has `limit = Long.MAX_VALUE`, `SpaceQuotaSnapshot.java:34-35`).
- **Unit:** bytes. The shell accepts `LIMIT => '1G'`, `'512M'` etc. (parsed by `_parse_size`,
  `hbase-shell/src/main/ruby/hbase/quotas.rb:241-249`, which also rejects `<= 0`).
- **How it is set:** `hbase shell`:
  `set_quota TYPE => SPACE, TABLE => 't1', LIMIT => '1G', POLICY => NO_INSERTS`
  (`hbase-shell/src/main/ruby/shell/commands/set_quota.rb:109`), removed with `LIMIT => NONE`; or
  `Admin.setQuota(QuotaSettingsFactory.limitTableSpace(...))`. Online: no restart; it takes effect
  at the next Master `QuotaObserverChore` run and then the RegionServer `SpaceQuotaRefresherChore`
  run.
- **Prerequisite key:** `hbase.quota.enabled` (`QuotaUtil.java:70`, default `false`,
  `QuotaUtil.java:71`; not in `hbase-default.xml`) must be `true` in `hbase-site.xml` of Master and
  RegionServers; changing it needs a restart. Related timing keys (all `hbase-site.xml`, restart):
  `hbase.master.quotas.observer.chore.period` (60000 ms, `QuotaObserverChore.java:58-59`),
  `hbase.master.quotas.observer.chore.delay` (15000 ms), `hbase.master.quotas.observer.report.percent`
  (0.95, `QuotaObserverChore.java:68-70`), `hbase.master.quotas.region.report.retention.millis`
  (600000), `hbase.regionserver.quotas.region.size.reporting.chore.period` (60000 ms,
  `RegionSizeReportingChore.java:43-45`) and `.delay` (30000), `hbase.regionserver.quotas.fs.utilization.chore.period`
  (300000 ms, `FileSystemUtilizationChore.java:44-46`) and `.delay` (60000),
  `hbase.regionserver.quotas.policy.refresher.chore.period` (60000 ms,
  `SpaceQuotaRefresherChore.java:46-48`) and `.delay` (15000).
- **Readers:** HMaster (`QuotaObserverChore`, decision); RegionServers (enforcement of the policy
  and the bulk-load check using the snapshot's `limit`).
- The violation policy (`DISABLE`, `NO_WRITES_COMPACTIONS`, `NO_WRITES`, `NO_INSERTS`) is the other
  half of the same quota; it selects the action, not the amount.

**A2. What it caps.** Disk: the bytes of the table's **HFiles** under `hbase.rootdir`
(`<rootdir>/data/<ns>/<table>/<region>/<cf>/`), as logical file lengths, plus the sizes of HBase
snapshots of the table that the `SnapshotQuotaObserverChore` attributes to it. The quantity compared
is `sum` = Σ over reported regions of the region size + snapshot sizes
(`TableQuotaSnapshotStore.java:98-103`). A region size is Σ over its stores of `getHFilesSize()`
(`FileSystemUtilizationChore.java:155-163`), i.e. the reader length of store files that are HFiles
(not reference files) (`HStore.java:1856-1859`, `StoreUtils.java:191-194`), incremented between
chore runs by flushed output bytes (`HRegion.java:3024-3029`) and bulk-loaded bytes
(`RSRpcServices.java:2478-2484`). Physical HDFS replicas, WALs, memstore contents, archived
(compacted-away) files not referenced by a snapshot, and `.tmp` files are not counted.

**A3. Mechanism.**
1. RegionServer `FileSystemUtilizationChore` computes each online primary region's HFile bytes and
   puts it in the `RegionSizeStore` (`FileSystemUtilizationChore.java:95-126`); flushes and bulk
   loads add deltas immediately (`HRegion.java:3027`, `RSRpcServices.java:2482`).
2. `RegionSizeReportingChore` sends the store to the Master (`RegionSizeReportingChore.java:84-87`);
   the Master records each size with a timestamp (`MasterRpcServices.java:2425-2437`,
   `MasterQuotaManager.java:701`).
3. Master `QuotaObserverChore._chore()` (`QuotaObserverChore.java:141-215`) snapshots the region
   sizes, prunes reports older than the retention, and drops tables for which fewer than
   `report.percent` of regions reported (`QuotaObserverChore.java:703-728`); such a table is moved
   *out* of violation (`QuotaObserverChore.java:184-203`).
4. For each table quota, `getTargetState` sums the usage and applies the check
   [`TableQuotaSnapshotStore.java:105`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java#L105):
   `sum <= sizeLimitInBytes` → `notInViolation()`; otherwise a status carrying the configured
   violation policy. It returns `new SpaceQuotaSnapshot(status, sum, sizeLimitInBytes)` (line 108),
   which reaches the given line 134. Namespace quotas: same check at `NamespaceQuotaSnapshotStore.java:92`,
   applied to tables without a table quota (`QuotaObserverChore.java:210-214`).
5. If the snapshot changed, `updateTableQuota` writes it to `hbase:quota`
   (`QuotaObserverChore.java:322-325`, `TableSpaceQuotaSnapshotNotifier.java:39-46`); for `DISABLE`
   it disables the table (`QuotaObserverChore.java:343-345`).
6. RegionServer `SpaceQuotaRefresherChore` reads snapshots from `hbase:quota` and enables or
   disables the policy enforcement (`SpaceQuotaRefresherChore.java:89-147`).
7. Every write RPC asks `ActivePolicyEnforcement.getPolicyEnforcement(region).check(mutation)`
   (`RSRpcServices.java:688`, `:702`, `:710`, `:1064`, `:3089`). With `NO_INSERTS`, Put/Append/Increment
   throw `SpaceLimitingException` (`NoInsertsViolationPolicyEnforcement.java:45-51`), a
   `DoNotRetryIOException` (`SpaceLimitingException.java:28`, `QuotaExceededException.java:27`);
   `NO_WRITES` also rejects Deletes; `NO_WRITES_COMPACTIONS` also stops compactions; `DISABLE`
   disables the table.
8. Bulk loads, even when not in violation: a table with a quota snapshot gets a
   `DefaultViolationPolicyEnforcement` initialised with that snapshot
   (`SpaceViolationPolicyEnforcementFactory.java:91-108`); `computeBulkLoadSize` computes
   `limit - usage` from the snapshot fields (`DefaultViolationPolicyEnforcement.java:63`, reading the
   field set at line 134) and rejects the request when the files' total exceeds it
   ([`DefaultViolationPolicyEnforcement.java:72`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DefaultViolationPolicyEnforcement.java#L72),
   called from `RSRpcServices.java:2436-2446`).

Overshoot and bypass paths:
- **Detection lag:** writes are accepted until the Master has seen the usage (reporting period) and
  run its check (observer period) and the RegionServer has refreshed (refresher period). With
  defaults that is up to about 3 minutes, plus up to 5 minutes for sizes that change only through
  the FS chore (e.g. after compactions). Everything written meanwhile lands on disk.
- **Memstore not counted:** data in the memstore and WAL is invisible until flushed; once flushed it
  counts, so an accepted-but-unflushed backlog (up to the flush size per region) ends up on disk
  above the limit.
- **Insufficient reports:** if < 95 % of regions reported (e.g. after a restart or region moves), the
  table is taken out of violation (`QuotaObserverChore.java:184-203`) and writes resume.
- **Bulk-load check per request:** each region's bulk-load RPC compares only its own files against
  `limit - usage` from a possibly stale snapshot; concurrent bulk loads into different regions can
  together exceed the limit.
- **Compaction:** during a compaction input and output files coexist; compacted inputs move to the
  archive and are freed by the discharger/cleaner, not counted unless a snapshot refers to them.
- **`NO_INSERTS` allows Deletes**, which add tombstones (small growth).

**A4. Other consumers.** Outside this quota on the same disk: WALs (`hbase.wal.dir`, oldWALs),
the archive directory, `hbase:meta`/`hbase:quota` and other tables without a quota, HDFS
replication factor (×3 physical bytes on HDFS), `.tmp` during flush/compaction, logs
(`HBASE_LOG_DIR`), ZooKeeper data. In memory: nothing (this quota does not touch heap).

**A5. Evidence beyond the source.**
- HBASE-16961 "FileSystem Quotas" (umbrella, fixed in 2.0.0): RegionServers compute region sizes and
  report them; the Master sums them and tells RegionServers to limit further growth of a violating
  table: https://issues.apache.org/jira/browse/HBASE-16961
- Existing tests in the tree: `hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaBasicFunctioning.java`
  (writes until violation for each policy), `TestSpaceQuotaOnBulkLoad.java` (bulk load rejected when
  files exceed `limit - usage`), `SpaceQuotaHelperForTests.java:101-116` (chore periods shortened to
  1 s for tests).
- The reference guide's quota chapter was not reachable in the fetched page (https://hbase.apache.org/book.html); nothing relied on from it.

## B. Verification solution

**B1. Claim under test.** With a table space quota of `L` bytes and policy `NO_INSERTS`, a writer
that keeps inserting is rejected once the table's flushed HFile bytes exceed `L`, so the table's
HFile bytes on disk stop at `L` plus a bounded overshoot that depends on write rate × detection lag
(and flush granularity), not on how much the writer attempts. Without the quota the same writer
drives the table far past `L`.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven ≥ 3.5. Copy the tree to local disk
(`rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, `WORK` on local disk with ≥ 20 GB free) and work there.
Add the test file
`$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaLimitCap.java`
(same package as `SpaceQuotaHelperForTests`, so its package-private `updateConfigForQuotas` can be
called). JUnit 5 like the neighbouring tests (`@Tag(LargeTests.TAG)`, `@BeforeAll`/`@AfterAll`).
Build: `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
Run: `mvn -pl hbase-server test -Dtest=TestSpaceQuotaLimitCap#<method> -Dhadoop.profile=3.0`
(surefire default heap is enough; data under `hbase-server/target/test-data`, local disk).

> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc99`, run folder `$B` = `/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1`.
> The source copy is `copy-source.sh pc99:$B/src` (from the repository's `systems/hbase/source/`, `rel/2.6.7`), not an rsync
> of `~/hbase-2.6.7`. **No `mvn install`** (it would overwrite the shared `~/.m2` 2.6.7 artifacts that the node build already
> installed): the test file goes to `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/` and the whole class runs
> once with `mvn -B -pl hbase-server test -Dtest=TestSpaceQuotaLimitCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.timeout=2400` (Maven online; JDK 8; fork heap `-Xmx2200m` from `hbase-surefire.argLine`, root `pom.xml:728,739`).
> The class is tagged **`@Tag(MediumTests.TAG)`**, like `TestSpaceQuotaOnBulkLoad`, not `LargeTests`: the default profile runs
> only the Small and Medium groups (`pom.xml:718-719`), so a LargeTests class would be skipped even with `-Dtest`. Methods run
> in name order (`@TestMethodOrder(MethodName)`): `t1Cap2m`, `t2Cap8m`, `t3Cap32m`, `t4NoFlush`, `t5ControlNoQuota`,
> `t6BulkLoad`. The verdict is read from the printed lines (`unit-lines.txt`, `analyze.py`), not from JUnit assertions; the
> test asserts only set-up conditions. Script: `harness/unit-run.sh`.

Test setup (`@BeforeAll`): `HBaseTestingUtility TEST_UTIL`; `conf = TEST_UTIL.getConfiguration()`;
`SpaceQuotaHelperForTests.updateConfigForQuotas(conf)` (sets `hbase.quota.enabled=true` and all quota
chore periods and delays to 1000 ms); `TEST_UTIL.startMiniCluster(1)` (in-JVM MiniDFS + 1 Master +
1 RS); wait until `hbase:quota` exists (`TEST_UTIL.waitTableAvailable(QuotaUtil.QUOTA_TABLE_NAME)`).

**B2b. Knobs.**
- `L` (the quota `sizeLimit`) ∈ {2 MiB, 8 MiB, 32 MiB}, set by
  `admin.setQuota(QuotaSettingsFactory.limitTableSpace(tn, L, SpaceViolationPolicy.NO_INSERTS))`
  on a fresh table per value. Three values to see whether the final usage tracks `L` (slope 1)
  with a roughly constant overshoot.
- `flushEach` ∈ {true, false}: flush after every 1 MiB batch, or never (data stays in memstore,
  default flush size 128 MiB ≫ written bytes). Shows what the operand counts.
- Control knob: no quota set (positive control).

**B2c. Workload.** Table `cap_<L>` with one family `f`, `COMPRESSION => NONE`,
`DATA_BLOCK_ENCODING => NONE`, `COMPACTION_ENABLED => false` (so file sizes only grow by flushes),
one region. Writer loop: batch = 16 Puts, row key `String.format("r%08d", i)`, one 64 KiB value of
`Random(42)` bytes each → 1 MiB of values per batch; after each batch, `admin.flush(tn)` if
`flushEach`; then `Thread.sleep(500)`. Stop after the first batch that throws an exception whose
cause chain contains `SpaceLimitingException` (client sees `RetriesExhaustedWithDetailsException`
with that cause, or the `SpaceLimitingException` itself), or after `W = 4·L` attempted bytes.
Arithmetic: at ~2 MiB/s, `4·L` takes 4 s (L = 2 MiB) to 64 s (L = 32 MiB); with all chores at 1 s,
detection lag is ≤ ~3–4 s, i.e. ≤ ~8 MiB of overshoot, so the limit is reached and passed well
before `W` for every `L`. For `flushEach = false` use `L = 8 MiB`, `W = 32 MiB`, then after the
loop call `admin.flush(tn)` and continue writing 4 more batches.

> **A2 (2026-12-08, stage-4 audit; workload, before any reading).** (1) **One region, no split:** every table of both tiers is
> created with `SPLIT_POLICY => DisabledRegionSplitPolicy`. Under the default `SteppingSplitPolicy` the only region splits at
> 2 × flush size = 256 MiB; its daughters hold reference files, which `getHFilesSize` does not count (`HStore.java:1856-1859`),
> and the split parent is skipped (`FileSystemUtilizationChore.java:113-117`), so a split would reset the operand mid-run (the
> cluster 1 GiB run and the 768 MiB control pass 256 MiB). (2) **Distinct table per run** instead of re-creating one name:
> unit `cap_2m`, `cap_8m`, `cap_32m`, `noflush_8m`, `ctl`, `bl_8m`. (3) **W = max(4·L, L + 24 MiB)** (2 → 26, 8 → 32,
> 32 → 128 MiB): at about one 1 MiB batch per second (Put + flush + 0.5 s sleep) and up to ~5 s of lag, the filed W = 8 MiB at
> L = 2 MiB could end just as the rejection arrives; reaching W now means "not capped". (4) **`testNoFlush`:** after the 32
> unflushed batches and the explicit `admin.flush(tn)`, keep writing batches (no flush) until the first rejection or 20
> batches, then flush, wait 5 s and take the final readings (the filed "4 more batches" ≈ 2.4 s is shorter than the lag, so it
> could show no rejection at all). (5) After every flush the test lists the table's HFiles on the MiniDFS and prints their total
> (`BATCH` line), so the flushed bytes at the first rejection are observed, not inferred.

Bulk-load sub-test (secondary check at `DefaultViolationPolicyEnforcement.java:72`): fresh table
with quota `L = 8 MiB`, wait until the RS snapshot has `getLimit() == L`
(`rs.getRegionServerSpaceQuotaManager().copyQuotaSnapshots().get(tn)`, as in
`TestSpaceQuotaOnBulkLoad.java:118-131`); generate one HFile with `HFileTestUtil.createHFile(conf,
fs, path, f, q, startKey, endKey, numRows)` sized ≈ 6 MiB (A) and another ≈ 10 MiB (B, > L −
usage); bulk load each with `BulkLoadHFiles.create(conf).bulkLoad(tn, dir)`.

> **A3 (2026-12-08, stage-4 audit; bulk-load sub-test, before any reading).** The filed B (≈ 10 MiB) is larger than L = 8 MiB by
> itself, so its rejection would not show the `limit - usage` term, and B loaded right after A could be checked against a
> RegionServer snapshot that still says usage 0. Replaced by: **A** = 80 cells × 64 KiB (≈ 5.25 MB) loaded first; then wait
> (≤ 30 s) until the RegionServer snapshot (`copyQuotaSnapshots().get(tn)`) has `usage ≥ len(A)`; then **B** = 80 cells
> (≈ 5.25 MB; B ≤ L, but B > L − usage ≈ 3.1 MB) must be rejected; then **C** = 32 cells (≈ 2.1 MB ≤ L − usage) must be
> accepted (the disallow is the arithmetic, not "everything after A"). The HFiles are written by the test with
> `HFile.getWriterFactoryNoCache(conf)` (64 KiB block, no compression, `Random(42)` values, `BULKLOAD_TIME_KEY` file info,
> as `HFileTestUtil` does), because `HFileTestUtil.createHFile` does not give a chosen byte size. Table `bl_8m`, same
> descriptor as A2.

**B2d. Observables and instruments.**
- The check's operands, each poll: `SpaceQuotaSnapshotView s = admin.getCurrentSpaceQuotaSnapshot(tn)`
  (the Master's snapshot built at `TableQuotaSnapshotStore.java:108`, deserialised through the given
  constructor): `s.getUsage()` (= `sum`), `s.getLimit()` (= `sizeLimitInBytes`),
  `s.getQuotaStatus().isInViolation()`. Poll every 500 ms from a second thread, log
  `(t, usage, limit, inViolation)`.
- Ground truth on the MiniDFS: `fs.getContentSummary(CommonFSUtils.getTableDir(CommonFSUtils.getRootDir(conf), tn)).getLength()`
  and the sum of `*/f/*` HFile lengths (`fs.listStatus` on the family directory) at the end.
- Writer: bytes accepted (batches that returned without exception) and the time of the first
  rejection.
- Not directly observable: the RS-side enforcement state between refreshes (inferred from
  rejections); the exact lag split per chore.

> **A4 (2026-12-08, stage-4 audit; retained copies and noise, counted before the freeze).** Every byte source of the observed
> quantities, traced in the pinned source: (a) the operand `sum` = Σ `StoreFileReader.length()` of the region's HFiles
> (`StoreUtils.java:191-194`), i.e. exactly the HFile file lengths: the 16 cells of a batch (key 9 + 1 + 1 + 8 + 1 + 4 B
> lengths, 2 B tags length, mvcc vlong, value 65,536 B), one 33 B block header and 4 B checksum per 16 KiB per data block, the
> block index, the ROW bloom chunk, file info and trailer — about 0.3 % over the value bytes; (b) a flush adds its output size
> at once (`HRegion.java:3024-3029`) and the FS chore resets the absolute value every period (`FileSystemUtilizationChore.java:
> 124`): a chore that reads the new file between the flush commit and the increment counts it twice until its next run (≤ 1 s
> here), so a single poll can be high by one flush; the final readings are taken ≥ 5 s after the last flush; (c) the table
> directory on the MiniDFS also holds `.tabledesc` and `.regioninfo` (< 2 KB, in `getContentSummary` but not in `sum`);
> (d) memstore and WAL bytes are not in `sum` until flushed; every accepted batch is flushed before the final reading;
> (e) nothing is archived (compactions disabled, no snapshots). Allowances therefore: HFile bytes vs accepted value bytes
> ×[1, 1.03]; reported usage vs HFile bytes ±1 %; contentSummary vs HFile bytes [0, +1 %]; no allowance on counts. No heap
> quantity is banded, so no JVM warm-up arm is needed (the order-7 lesson concerns heap baselines).

**B2e. Procedure.**
1. Build (B2a). Start the mini cluster (`@BeforeAll`).
2. For each `L` in {2, 8, 32} MiB (method `testCap_<L>`): create table, set quota, wait until
   `getCurrentSpaceQuotaSnapshot(tn)` is non-null with `getLimit() == L` (≤ 30 s), start poller, run
   writer with `flushEach = true`, after stop wait 10 s (several chore cycles), flush once more,
   wait 5 s, record final `usage`, HFile bytes, accepted bytes, first-rejection time and the usage
   seen at that time. Then write 3 more single Puts and record that each is rejected.
3. `testNoFlush`: `L = 8 MiB`, `flushEach = false`, as in B2c; record whether any rejection happens
   before the explicit flush and how soon after it.
4. `testControlNoQuota`: same writer as step 2 with `L`-sized loop bound `W = 32 MiB`, no quota set;
   record final HFile bytes.
5. `testBulkLoad`: per B2c; record whether A and B are accepted, and the table HFile bytes after
   each.
6. `@AfterAll`: `TEST_UTIL.shutdownMiniCluster()`.

**B2f. Predictions.**
- For each `L`: `inViolation` becomes true only after a poll shows `usage > L`; first rejection
  occurs within ~5 s of the first poll with `usage > L`. Final `usage` (and final HFile bytes,
  which should agree with it within 1 %) satisfies `L < usage_final ≤ L + 10 MiB`; accepted bytes ≈
  usage_final (HFile overhead ≤ ~3 %); overshoot `usage_final − L` is similar (within ±5 MiB) for
  all three `L`, so `usage_final` grows with slope ≈ 1 in `L`. All post-violation Puts rejected.
- `testNoFlush`: no rejection while unflushed (usage stays ≈ 0 even after 32 MiB written); after the
  explicit flush usage jumps to ≈ 32 MiB > L and Puts are rejected within ~5 s. Final HFile bytes
  ≈ 32 MiB (4·L) — the cap does not cover unflushed data.
- Control: all 32 MiB accepted, HFile bytes ≈ 32 MiB (≫ L for L = 2 and 8 MiB).
- Bulk load: A (6 MiB ≤ 8 MiB − 0) accepted; then B (10 MiB > 8 MiB − ~6 MiB) rejected with
  `SpaceLimitingException` "… exceed the limits of a space quota", table HFile bytes unchanged by B.

> **A5 (2026-12-08, stage-4 audit; frozen bands and verdict words, before any reading).** B2f stated exactly. Per
> L ∈ {2, 8, 32} MiB: **U1** a batch is rejected with `SpaceLimitingException` ("Puts are disallowed due to a space quota")
> before W; **U2** `L < usage_final ≤ L + 10 MiB` (Master snapshot after the final flush + 5 s); **U3** |usage_final − HFile
> bytes| ≤ 1 % and contentSummary length ∈ [HFile bytes, 1.01 × HFile bytes]; **U4** accepted value bytes ≤ HFile bytes_final ≤
> 1.03 × accepted value bytes; **U5** no rejection while flushed usage ≤ L: the HFile bytes printed after the last accepted batch
> are > L, and every poll with `inViolation = true` has `usage > limit`; **U6** all 3 post-violation single Puts rejected;
> **U7** the overshoots `usage_final − L` differ pairwise by ≤ 5 MiB ("similar within ±5 MiB"); **U8** a poll shows
> `getLimit() == L` before the writer starts. `testNoFlush`: **N1** none of the 32 unflushed batches is rejected and every poll
> before the flush shows usage < 1 MiB; **N2** the largest poll after the flush is in [32 MiB, 1.03 × 32 MiB + 1 MiB per batch
> accepted after the flush]; **N3** a rejection within the 20 post-flush batches; **N4** final HFile bytes ≥ 32 MiB = 4·L.
> Control: **C1** all 32 batches accepted; **C2** HFile bytes_final ∈ [32 MiB, 1.03 × 32 MiB]. Bulk load (A3): **BL1** A
> accepted; **BL2** B rejected with `SpaceLimitingException` / "exceed the limits of a space quota" and HFile bytes unchanged
> by it; **BL3** C accepted. **Recorded, not banded** (the claim does not need them; order-3 lesson): the delay from the first
> poll with usage > L to the first rejection (expected ≤ 5 s) and the flush-to-rejection delay in `testNoFlush`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Rejections start after `usage > L`; `L < usage_final ≤ L + 10 MiB` for all `L`; control reaches 32 MiB | Claim supported: the limit caps flushed HFile bytes with bounded overshoot |
| Writes never rejected though `usage` ≫ `L` (with quota) | Claim wrong: check or enforcement does not act |
| `usage_final − L` grows with `L` or ≈ `4·L − L` | Claim wrong: not a cap, only a late/partial reaction |
| Violation while `usage ≤ L` | Check is not `sum <= limit` as traced (wrong mechanism) |
| `usage` reported ≠ HFile bytes on MiniDFS by > 5 % | Operand does not measure disk as traced (A2) |
| `testNoFlush` rejects before flush | Operand counts memstore (A2 wrong) |
| Control also stops near `L` | Something other than the quota stops writes; result inconclusive |
| `getLimit()` never equals `L` | Quota not applied (setup failure), not confirmed |
| Bulk load B accepted | Secondary check at `DefaultViolationPolicyEnforcement.java:72` not effective |

> **A5 (cont., 2026-12-08; verdict words for B2g).** **Confirmed — caps**: U1–U8 for all three L, N1–N4, C1–C2 and BL1–BL3
> (row 1). **Confirmed — caps only on some paths (bypass)**: as row 1 but BL2 fails (B loaded past `limit − usage`; B1's
> writer claim held, bulk load bypasses it). **Refuted — does not cap**: row 2 (U1 fails with usage ≫ L) or row 3 (an
> overshoot ≥ 2·L, or U7 fails with the overshoot rising with L) while C1 holds. **Partial** (does not settle): rows 4–6 (the
> mechanism differs from the trace: U5, U3 beyond 5 %, N1) or any other U/N/C/BL band missed. **Invalid**: row 7 (C1 fails).
> **Not confirmed**: row 8 (U8 fails) or the test cannot run.

**B2h. Controls.** No-quota control (same workload drives usage past `L`); compression and
encoding off and compactions disabled so HFile bytes ≈ value bytes and only flushes change them;
independent ground truth (MiniDFS file lengths) next to the reported operand; fresh table per `L`
so no carried-over usage; a fixed random seed.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, JDK 8, Maven ≥ 3.5. Build in the local copy:
`cd $WORK/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$RUN/hbase-2.6.7` (`RUN` = a run directory
on local disk, e.g. under `/mydata`, with ≥ 20 GB free; check `df -h $RUN`). Daemons: HBase
**standalone mode** (one JVM hosting HMaster, one RegionServer and ZooKeeper) on the local
filesystem. `conf/hbase-env.sh`: `export HBASE_HEAPSIZE=2G`, `export HBASE_LOG_DIR=$RUN/logs`,
`export HBASE_PID_DIR=$RUN/pids`. `conf/hbase-site.xml`:

```xml
<property><name>hbase.cluster.distributed</name><value>false</value></property>
<property><name>hbase.rootdir</name><value>file://$RUN/hbase</value></property>   <!-- expand $RUN -->
<property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
<property><name>hbase.quota.enabled</name><value>true</value></property>
<property><name>hbase.master.quotas.observer.chore.period</name><value>5000</value></property>
<property><name>hbase.master.quotas.observer.chore.delay</name><value>5000</value></property>
<property><name>hbase.regionserver.quotas.region.size.reporting.chore.period</name><value>5000</value></property>
<property><name>hbase.regionserver.quotas.region.size.reporting.chore.delay</name><value>5000</value></property>
<property><name>hbase.regionserver.quotas.policy.refresher.chore.period</name><value>5000</value></property>
<property><name>hbase.regionserver.quotas.policy.refresher.chore.delay</name><value>5000</value></property>
<property><name>hbase.regionserver.quotas.fs.utilization.chore.period</name><value>10000</value></property>
<property><name>hbase.regionserver.quotas.fs.utilization.chore.delay</name><value>10000</value></property>
```
(`hbase.wal.dir` defaults under `hbase.rootdir`, so it is on `$RUN` too.) All changes need a
restart; the quota itself is set online.

> **A6 (2026-12-08, stage-4 audit; runbook only).** **No build**: the node's built distribution is copied,
> `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $RUN/hbase-2.6.7` with `RUN` = `/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1/cluster` (never `mvn install` or
> `assembly` from a case copy; `environment.md` §3–4). `HBASE_CONF_DIR=$RUN/conf` (copy of the shipped `conf/`, with the
> hbase-site.xml above, `$RUN` expanded) and `HBASE_HEAPSIZE=2G`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` exported in `$RUN/conf/hbase-env.sh`;
> `JAVA_HOME` = JDK 8; `hadoop` off `PATH`; **`ulimit -n 65536`** in the shell that starts the daemon (soft limit 1024 on the
> node, hard 1048576): at L = 1 GiB the region holds ≈ 270 HFiles, each with a data stream and, on the checksummed local
> file system, a `.crc` stream, next to ≈ 270 jars. `log4j2.properties` adds `org.apache.hadoop.hbase.quotas` at DEBUG and
> `QuotaObserverChore` at TRACE (the Master's per-chore region sizes and the `moved into violation` decision); the
> layout's `%.1000m` message cut is widened to `%.8000m` so the region-size line is never cut. Standalone
> `start-hbase.sh` starts only the master JVM (no ssh); after `stop-hbase.sh` the script waits for the JVM pid itself.
> Distinct tables per run (A2): `qcap_64m`, `qcap_256m`, `qcap_1g`, `qctl`, `qtime_256m`, each created with
> `SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'`; after its final readings each table is
> unquota'd, disabled and dropped (frees its file descriptors). The writer runs as `hbase shell -n $RUN/w.rb < /dev/null`
> (stdin closed so the shell exits after the script). Script: `harness/cluster-run.sh`, `w.rb` as filed.

**B3b. Knobs.**
- `LIMIT` ∈ {64M, 256M, 1G} (shell `set_quota TYPE => SPACE, TABLE => 'qcap', LIMIT => '<L>', POLICY => NO_INSERTS`),
  online, fresh table per value. Spread of 16× to show slope 1 vs. constant overshoot.
- Timing knob (one extra run at `LIMIT => '256M'`): restore the chore periods to their defaults
  (delete the eight chore properties, restart) to show the overshoot grows with detection lag.
- Positive control: same workload, no quota.

**B3c. Workload.** Through the normal client (Java API from JRuby in `hbase shell`). Create:
`create 'qcap', {NAME => 'f', COMPRESSION => 'NONE', DATA_BLOCK_ENCODING => 'NONE'}, {COMPACTION_ENABLED => false}`.
Script `$RUN/w.rb` (run with `$RUN/hbase-2.6.7/bin/hbase shell -n $RUN/w.rb`; arguments via env
`TBL`, `MAXMB`):

```ruby
include Java
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
tn = TableName.valueOf(ENV['TBL']); max_mb = ENV['MAXMB'].to_i
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
tbl = conn.getTable(tn); adm = conn.getAdmin
rnd = java.util.Random.new(42); acc = 0; i = 0
(1..max_mb).each do |mb|
  puts_ = java.util.ArrayList.new
  16.times do
    v = Java::byte[65536].new; rnd.nextBytes(v)
    p = Put.new(Bytes.toBytes(format('r%09d', i))); i += 1
    p.addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), v); puts_.add(p)
  end
  begin
    tbl.put(puts_); acc += 1
  rescue Java::JavaIo::IOException => e
    STDOUT.puts "#{Time.now.to_f} REJECTED at batch #{mb}: #{e.message[0, 200]}"; break
  end
  adm.flush(tn) if mb % 4 == 0
  STDOUT.puts "#{Time.now.to_f} accepted_mb=#{acc}" if mb % 16 == 0
  sleep 0.5
end
adm.flush(tn); STDOUT.puts "DONE accepted_mb=#{acc}"
tbl.close; adm.close; conn.close
```

> **A8 (2026-12-08, run 1, runbook defect 1; runbook only, B3f/B3g unchanged).** In the HBase 2.6.7 shell the script's first line
> `include Java` fails (`NoMethodError: undefined method 'include' for #<HBaseReceiver>`: `hbase shell -n <file>` evaluates the
> file in the IRB workspace of an `HBaseReceiver`, not at the JRuby top level) and `-n` stops the script, so no Put was sent
> (first attempt 08:07:12–08:07:23 UTC, `run1/cluster/attempt1/`). Fix: the line is dropped; the shell already runs JRuby with
> the Java integration loaded, so the `java_import` lines, `Java::byte[]`, `java.util.Random` and `rescue Java::JavaIo::IOException`
> work unchanged (checked without a cluster, `harness/w-syntax-check.rb`, `run1/cluster/defect1-syntax-check.txt`). The rest of
> `w.rb` is as filed. The cluster tier restarts from its beginning (new HBase data, logs and outputs).

> **A9 (2026-12-08, run 1, runbook defect 2; instrument only, B3f/B3g and A7 bands unchanged).** The Master JMX attribute is
> `tag.tableSpaceQuotaOverview` (the metrics2 tag prefix), and its value is `[{table=<t>, usage=<n>, limit=<m>}]`, not JSON. The
> sampler and the final reading asked for `tableSpaceQuotaOverview` and recorded `-` (second attempt, 08:11:53–08:13:55 UTC,
> `run1/cluster/attempt2/`), so K4's JMX operand was not observed. Fix: `cluster-run.sh` reads `tag.tableSpaceQuotaOverview`,
> `analyze.py` parses `table=<t>, usage=<n>`. The cluster tier restarts from its beginning again.
Rate ≤ 2 MiB/s, flush every 4 MiB. `MAXMB = 3 × L` (192, 768, 3072). Detection lag with 5 s chores
≤ ~5 (report) + 5 (observer) + 5 (refresher) + slack 5 = 20 s → ≤ 40 MiB accepted after crossing,
plus ≤ 4 MiB unflushed: overshoot bound 48 MiB. Duration ≤ 3072 MiB / 2 MiB/s ≈ 26 min for the 1G
control, much less with the quota. Default-period run: lag up to ~60 + 60 + 60 s → overshoot up to
~360 MiB.

**B3d. Observables and instruments.**
- Actual disk: `du -sb $RUN/hbase/data/default/qcap` (all regions; includes `.tabledesc`,
  `.regioninfo`, small) and `find $RUN/hbase/data/default/qcap -path '*/f/*' -type f -printf '%s\n' | awk '{s+=$1} END{print s}'`
  (HFile bytes only); `du -sb $RUN/hbase/archive $RUN/hbase/WALs $RUN/hbase/oldWALs` for A4
  consumers; `df -B1 $RUN`. Sample every 5 s by a shell loop writing to `$RUN/du.csv`.
- Check operands: shell `list_quota_snapshots` (usage/limit/policy as seen by RS) and Master JMX
  `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas'` tag
  `tableSpaceQuotaOverview` (JSON with usage and limit per table, `MetricsMasterQuotaSourceImpl.java:111-115`),
  every 5 s.
- Writer log: accepted MiB and rejection time.
- Not directly observable: per-chore lag; RS memstore contents of the table (inferable from
  `/jmx` `Hadoop:service=HBase,name=RegionServer,sub=Regions` memstore size if needed).

> **A7 (2026-12-08, stage-4 audit; instruments and retained copies).** `hbase.rootdir` is `file://`, i.e. Hadoop's checksummed
> `LocalFileSystem`, which writes a sidecar `.<file>.crc` (8 B header + 4 B per 512 B ≈ 0.78 %) next to every file. **H** is
> therefore the HFile bytes only: `find $RUN/hbase/data/default/<t> -path '*/f/*' -type f ! -name '*.crc'`; the `.crc` bytes
> are sampled separately. `du -sb` of the table dir counts the HFiles, their `.crc` sidecars, `.tabledesc`/`.regioninfo` and
> directory entries (4 KiB each), so du ∈ [H, 1.01 H] for H ≥ 64 MiB (0.78 % + < 0.1 %). The operand is exactly H once the
> last flush is reported (A4 (a), (b)). Sampler every 5 s to `$RUN/out/du-<t>.csv`: time, H, crc bytes, `du -sb` of the table
> dir, of `WALs`, `oldWALs`, `archive`, `df -B1`, and the Master JMX `tableSpaceQuotaOverview` tag. The decision is observed
> in the Master log (TRACE `Processing <t> with current=…, target=…`, DEBUG `moved into violation`).

**B3e. Procedure.**
1. Build and unpack (B3a); write `hbase-site.xml`/`hbase-env.sh`; `mkdir -p $RUN/{logs,pids,tmp,zk}`.
2. `$RUN/hbase-2.6.7/bin/start-hbase.sh`; wait until `echo "list" | hbase shell -n` works and
   `hbase:quota` is listed (`list_namespace_tables 'hbase'`).
3. For each `L` in {64M, 256M, 1G}: `disable 'qcap'; drop 'qcap'` if present; `create` as in B3c;
   `set_quota TYPE => SPACE, TABLE => 'qcap', LIMIT => '<L>', POLICY => NO_INSERTS`; wait until
   `list_quota_snapshots` shows `qcap` with the limit (≤ 30 s); start the 5 s sampler; run
   `TBL=qcap MAXMB=<3L in MiB> hbase shell -n $RUN/w.rb | tee $RUN/w-<L>.log`; wait 60 s; take final
   readings (du, HFile bytes, JMX, `list_quota_snapshots`); try `put 'qcap','x','f:q','v'` in the
   shell and record the error; stop the sampler; `set_quota TYPE => SPACE, TABLE => 'qcap', LIMIT => NONE`.
4. Positive control: fresh `qcap`, no quota, `MAXMB=768`; record final HFile bytes.
5. Timing run: `stop-hbase.sh`, remove the eight chore properties, `start-hbase.sh`, repeat step 3
   for `L = 256M` only with `MAXMB=1024`.

> **A6 (cont., 2026-12-08; waits).** The step-3 wait for `list_quota_snapshots` to show the table is ≤ 60 s with 5 s chores
> (FS chore 10 s + report 5 s + observer 5 s + refresher 5 s, plus a shell start per check) and **≤ 600 s in the timing run**:
> the Master ignores a table until its region has a size report (`QuotaObserverChore.java:703-728`), and a new region gets one
> only from the FS chore (default delay 60 s, period 300 s) or a flush, then 60 s each for report, observer and refresher.
> If the wait times out the writer still runs (its first flush creates the report) and the timeout is recorded.
6. `stop-hbase.sh`; `jps` must show no `HMaster`/`HRegionServer`/`HQuorumPeer`; kill leftover by
   pid only if listed.

**B3f. Predictions.**
- With 5 s chores, for each `L`: writer rejected; final HFile bytes `H` satisfy `L < H ≤ L + 48 MiB`
  (e.g. 64 MiB → (64, 112], 256 MiB → (256, 304], 1 GiB → (1024, 1072] MiB); `du` of the table dir
  within +1 % of `H`; JMX/`list_quota_snapshots` usage within 2 % of `H` after the final wait;
  overshoot `H − L` roughly the same for all three `L`; the post-run shell Put fails with
  `SpaceLimitingException` "Puts are disallowed due to a space quota".
- Positive control: all 768 MiB accepted, `H ≈ 768 MiB` (≈ 3·256M).
- Default-period run (`L = 256M`): still rejected, but overshoot larger than in the 5 s run (expected
  ~100–360 MiB), `H ≤ L + 400 MiB`.
- WAL and archive directories grow independently of the quota (not counted).

> **A7 (cont., 2026-12-08; frozen bands and verdict words, before any reading).** 5 s chores, per L ∈ {64, 256, 1024} MiB:
> **K1** the writer prints `REJECTED` with "Puts are disallowed due to a space quota" before MAXMB; **K2** `L < H ≤ L + 48 MiB`
> (H after the 60 s wait); **K3** du of the table dir ∈ [H, 1.01 H]; **K4** JMX and `list_quota_snapshots` usage within 2 % of H;
> **K5** the post-run shell Put fails with "Puts are disallowed due to a space quota"; **K6** the Master's `moved into violation`
> for the table follows a chore whose summed region sizes for it are > L, and no such line appears while the sum is ≤ L.
> The K2 band (overshoot ≤ 48 MiB at every L) is the "overshoot roughly the same" test: a proportional overshoot would exceed
> 0.1 · L ≈ 102 MiB at 1 GiB; no separate spread band. Control: **KC1** `DONE accepted_mb=768`, no `REJECTED`; **KC2**
> H ∈ [768 MiB, 1.03 × 768 MiB]. Timing run (default chores, L = 256 MiB): **KT1** `REJECTED` before MAXMB; **KT2** H − L >
> the 5-s run's H − L at 256 MiB; **KT3** H ≤ L + 400 MiB; **KT4** post-run Put fails as K5. **Recorded, not banded:** WAL,
> oldWALs and archive sizes, the expected 100–360 MiB default-period overshoot, rejection times.
> **Verdict words for B3g.** **Confirmed — caps**: K1–K6 for all three L, KC1–KC2, KT1–KT4 (row 1). **Refuted — does not cap**:
> row 2 (no rejection, H ≈ MAXMB) or row 3 (H − L ≥ 0.1·L at 1 GiB and rising with L) while KC1 holds. **Partial** (does not
> settle): rows 4–6 (K6, K3 beyond 5 %, KT2) or any other band missed. **Not confirmed**: row 7 (control stops early, or the
> quota never appears and no rejection happens), or the tier cannot run.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `L < H ≤ L + 48 MiB` for all `L`, overshoot ~constant, control reaches ~3·L | Claim supported: the space quota caps table HFile bytes on disk (soft cap, bounded overshoot) |
| `H ≈ MAXMB` (no rejection) with quota set | Claim wrong: the limit does not cap disk |
| Rejection, but `H − L` grows proportionally with `L` | Claim wrong as a cap: reaction too late/partial |
| Rejection while reported usage ≤ `L` | Check differs from traced `sum <= sizeLimitInBytes` |
| `du` of table dir ≫ reported usage (> 5 %) | Usage operand does not reflect the actual disk resource (A2 incomplete) |
| Default-period overshoot not larger than 5 s run | Overshoot not driven by detection lag as traced (A3) |
| Control stops early too, or quota never shows in `list_quota_snapshots` | Not confirmed (setup problem) |

**B3h. Controls.** No-quota positive control with the identical writer; fresh table per run;
compactions disabled and no compression/encoding so disk bytes map to written bytes; table-dir
`du` separated from WAL/archive `du`; timing run varies only the chore periods; same random seed
and pacing.

**B4. Risks and cleanup.** Disk: worst case ~3 GiB table + ~3 GiB WAL/oldWALs per run, plus the
build (~5 GB in `~/.m2` and `$WORK`); keep all under local disk with ≥ 20 GB free, never in the
shared source tree or on shared storage. Ports: standalone uses 2181 (ZK), 16000/16010 (Master),
16020/16030 (RS); check they are free first (`ss -ltn`). Memory: one JVM with 2 GB heap; unit tier
one surefire JVM plus forked mini-cluster threads. Cleanup: `stop-hbase.sh`, `jps` shows no HBase
process, mini cluster shut down by `@AfterAll` (check `jps` for leftover surefire JVMs);
`rm -rf $RUN/hbase $RUN/zk $RUN/tmp` after copying logs and CSVs; remove `$WORK/hbase-src/hbase-server/target/test-data`.

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaSnapshot.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaSettingsFactory.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitSettings.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaExceededException.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaTableUtil.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RawAsyncHBaseAdmin.java (4123-4128)
- hbase-protocol-shaded/src/main/protobuf/Quota.proto
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NamespaceQuotaSnapshotStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaObserverChore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/FileSystemUtilizationChore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionSizeReportingChore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaRefresherChore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SnapshotQuotaObserverChore.java (keys)
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableSpaceQuotaSnapshotNotifier.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionServerSpaceQuotaManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/ActivePolicyEnforcement.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceViolationPolicyEnforcementFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitingException.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java (keys)
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/AbstractViolationPolicyEnforcement.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DefaultViolationPolicyEnforcement.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/NoInsertsViolationPolicyEnforcement.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (670-712, 2420-2495, 2775-2790)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (3010-3035)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (1856-1860)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java (191-199)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (2425-2440)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterWrapperImpl.java (195-212)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterQuotaSourceImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterQuotaSource.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/SpaceQuotaHelperForTests.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaBasicFunctioning.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaOnBulkLoad.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/util/HFileTestUtil.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/tool/BulkLoadHFiles.java (grep)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep; not used)
- hbase-shell/src/main/ruby/shell/commands/set_quota.rb
- hbase-shell/src/main/ruby/shell/commands/list_quota_snapshots.rb
- hbase-shell/src/main/ruby/hbase/quotas.rb
- hbase-common/src/main/resources/hbase-default.xml (grep: no quota keys)
- conf/hbase-site.xml
- https://issues.apache.org/jira/browse/HBASE-16961
- https://hbase.apache.org/book.html (fetched; quota section not found in the fetched part)

## D. Stage-4 feedback

**2026-12-08, stage 4 (autonomous AI session, node `pc99`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md)
(path `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md`).
- **Unit tier: Confirmed — caps.** Mini cluster, chores 1 s: final HFile bytes L + 1.02 / 1.06 / 1.22 MiB at L = 2 / 8 / 32 MiB, operand =
  MiniDFS HFile bytes exactly, every Put after the decision refused with `SpaceLimitingException` (NO_INSERTS); no-quota control 32 MiB;
  32 MiB unflushed accepted at L = 8 MiB with usage 0, rejection 1.6 s after the flush; bulk load B (≤ L, > L − usage) refused, C accepted.
- **Cluster tier: Confirmed — caps.** Standalone 2.6.7, chores 5 s: H = L + 12.2 / 13.8 / 19.2 MiB at L = 64M / 256M / 1G; Master
  decisions only on chores whose region sum > L (234 chores, 0 inconsistent); control 770 MiB; default 60 s chores at 256M: overshoot
  193.4 MiB, RegionServer refusal 55 s after the Master's decision.
- **Effect:** caps (soft cap). **Outcome class: true positive** (estimate positive). Amendments A1–A7 (audit, frozen sha256
  `4911ca42bc57d295d88abd952b54b4a996913708d0ec792b018d5a6f24a7914f`), A8–A9 (runbook defects 1–2 of the cluster tier).
- Owner calls (results §8): the KC1 parse fix (strict reading → weak true positive); memstore data as a bypass (`caps only on some
  paths`), class unchanged.
