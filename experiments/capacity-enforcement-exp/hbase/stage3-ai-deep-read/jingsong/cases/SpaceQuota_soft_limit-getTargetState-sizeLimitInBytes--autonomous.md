# SpaceQuota_soft_limit — verification solution  <!-- file: cases/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`TableQuotaSnapshotStore.java:105`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java#L105-L107) — `sum <= sizeLimitInBytes ? notInViolation() : new SpaceQuotaStatus(policy)` in `TableQuotaSnapshotStore.getTargetState` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`, a soft cap with a lag. The per-table space quota limit (`SpaceQuota.soft_limit`, set with `set_quota TYPE => SPACE, LIMIT => …`) is compared against the summed HFile bytes of the table's regions. Once the sum exceeds the limit, the violation policy is pushed to the RegionServers and new Puts, Appends, Increments and bulk loads are refused. So the table's HFile bytes stop growing at limit + (bytes written during about one cycle of three chores) + one flush. |
| Ground | — |

Name parts: `[constraint]` = `SpaceQuota_soft_limit` (protobuf field `soft_limit` of message
`SpaceQuota`; qualified because `TimedQuota` in the same `.proto` file also has a `soft_limit` field,
`Quota.proto:37`); `[function]` = `getTargetState`; `[operand]` = `sizeLimitInBytes`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** the table space quota limit, protobuf field `SpaceQuota.soft_limit`. In the client API it
  is the `sizeLimit` argument of `QuotaSettingsFactory.limitTableSpace(TableName, long sizeLimit,
  SpaceViolationPolicy)`. In the shell it is `LIMIT` in
  `set_quota TYPE => SPACE, TABLE => 't', LIMIT => '1G', POLICY => NO_INSERTS`.
- **Kind:** a runtime-set, per-table limit (a quota record). It is not a configuration key. It is
  stored in the `hbase:quota` system table and read back on every run of the master's
  `QuotaObserverChore`.
- **First declared:** [`Quota.proto:108`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-protocol-shaded/src/main/protobuf/Quota.proto#L108)
  `optional uint64 soft_limit = 1; // The limit of bytes for this quota`, inside `message SpaceQuota`
  (`Quota.proto:107-111`, next to `violation_policy`).
- **Path into the check:**
  - The shell calls `quotas.rb:241-263` (it parses `LIMIT` with `_parse_size`, then calls
    `QuotaSettingsFactory.limitTableSpace`).
  - `QuotaSettingsFactory.java:534-536` creates the settings with `new SpaceLimitSettings(...)`.
  - `SpaceLimitSettings.java:40-43` validates the value (`validateSizeLimit`, `:231-233`, rejects
    values below 0). `:88-90` builds the proto with `SpaceQuota.newBuilder().setSoftLimit(sizeLimit)`.
  - On the master, `MasterQuotaManager.setTableQuota` (`MasterQuotaManager.java:274-285`) writes it
    with `QuotaUtil.addTableQuota` into `hbase:quota`.
  - `QuotaObserverChore.processTablesWithQuotas` (`QuotaObserverChore.java:240`) reads it back with
    `tableSnapshotStore.getSpaceQuota(table)`, which calls `QuotaTableUtil.getTableQuota`
    (`TableQuotaSnapshotStore.java:71-84`).
  - `getTargetState` copies it into the local `sizeLimitInBytes = spaceQuota.getSoftLimit()`
    (`TableQuotaSnapshotStore.java:97`).
- **Unit:** bytes.
- **Default:** none. No quota exists unless set. There is no `hbase-default.xml` entry, because it
  is not a configuration key.
- **Prerequisite key:** the whole feature needs `hbase.quota.enabled`, which defaults to false
  (`QuotaUtil.java:70-71, 120-121`). It is not in `hbase-default.xml`, so the Java default `false`
  applies. It must be `true` in `hbase-site.xml` on the master and RegionServers before they start
  (a restart is needed):
  - The master starts `QuotaObserverChore` only if it is set (`HMaster.java:1299-1305`).
  - The RegionServer starts `FileSystemUtilizationChore` only if it is set
    (`HRegionServer.java:2408-2409`), and likewise `SpaceQuotaRefresherChore` and
    `RegionSizeReportingChore` (`RegionServerSpaceQuotaManager.java:78-95`).
  - `set_quota` is refused while it is unset (`MasterQuotaManager.java:599-601`).
- **How set:** online. You can `set_quota` or change the value at any time, with no restart. The
  next `QuotaObserverChore` run (`hbase.master.quotas.observer.chore.period`, default 60000 ms,
  `QuotaObserverChore.java:58-59`) applies it.
- **Who reads it:** the HMaster, in `QuotaObserverChore`.
- **Other sources that shape the effect:**
  - The violation policy (`SpaceQuota.violation_policy`).
  - The chore periods:
    - `hbase.regionserver.quotas.region.size.reporting.chore.period` (60 s,
      `RegionSizeReportingChore.java:43-45`)
    - `hbase.master.quotas.observer.chore.period` (60 s)
    - `hbase.regionserver.quotas.policy.refresher.chore.period` (60 s,
      `SpaceQuotaRefresherChore.java:46-48`)
    - `hbase.regionserver.quotas.fs.utilization.chore.period` (300 s,
      `FileSystemUtilizationChore.java:44-46`)
    - `hbase.master.quotas.snapshot.chore.period` (300 s, `SnapshotQuotaObserverChore.java:56-57`)
  - `hbase.master.quotas.observer.report.percent` (0.95, `QuotaObserverChore.java:68-70`).
  - `hbase.master.quotas.region.report.retention.duration` (600000 ms, `QuotaObserverChore.java:72-74`).
- **Namespace quotas:** they use the same proto field through `NamespaceQuotaSnapshotStore`. Only the
  table path is the target here.

**A2. What it caps.**
- **Resource:** disk, namely the HFile bytes of one table under `hbase.rootdir`
  (`<rootdir>/data/<ns>/<table>/<region>/<family>/<hfile>`).
- **Compared quantity:** `sum`, which is two parts added together.
  1. The per-region sizes last reported by the RegionServers (`TableQuotaSnapshotStore.java:98-101`).
     Each region size is the sum of `StoreFileReader.length()` over the region's HFiles
     (`FileSystemUtilizationChore.computeSize`, `FileSystemUtilizationChore.java:155-163` →
     `HStore.getHFilesSize`, `HStore.java:1856-1860` → `StoreUtils.getStorefilesSize`,
     `StoreUtils.java:191-195`).
  2. The sizes of snapshots of the table that are stored in `hbase:quota`
     (`getSnapshotSizesForTable`, `TableQuotaSnapshotStore.java:103, 118-148`).
- **Bytes are logical file lengths:** not multiplied by HDFS replication, without local-FS `.crc`
  files, and without memstore contents or WALs.

**A3. Mechanism.**
1. **RS, size bookkeeping.** After each flush the region's entry in the RS `RegionSizeStore` is
   raised by the flushed file size (`HRegion.java:3022-3030`). After a compaction it is changed by
   (new − old) HFile lengths (`HStore.java:1286-1321`). Bulk loads add their size
   (`RSRpcServices.java:2482`). Every 300 s, `FileSystemUtilizationChore.chore` recomputes the
   absolute size from the store files (`FileSystemUtilizationChore.java:73-125`, `put` at `:124`).
2. **RS → master report.** `RegionSizeReportingChore._chore` (every 60 s) sends the whole store to the
   master (`RegionSizeReportingChore.java:76-85` → `HRegionServer.reportRegionSizesForQuotas`,
   `HRegionServer.java:1411`). The master stores each report with a timestamp
   (`MasterRpcServices.java:2425-2438` → `MasterQuotaManager.addRegionSize`, `:701-705`).
3. **Master decision.** `QuotaObserverChore._chore` (every 60 s, `QuotaObserverChore.java:141-209`)
   works as follows:
   - It takes a snapshot of the region sizes (`:155`) and prunes reports older than 10 min (`:163`).
   - It builds the `TableQuotaSnapshotStore` (`:166`, `:211-222`).
   - It moves tables whose reported-region ratio is < 0.95 out of violation (`:172-201`, filter at
     `:701-735`). This is a bypass: such a table is treated as not in violation.
   - It calls `processTablesWithQuotas` (`:208`, `:236-258`), which calls `getTargetState` for each
     table.
4. **The check.** In `getTargetState`, `sizeLimitInBytes = spaceQuota.getSoftLimit()` (`:97`), `sum`
   = region sizes + snapshot sizes (`:98-103`), and then:
   [`TableQuotaSnapshotStore.java:105-107`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java#L105-L107)
   `SpaceQuotaStatus status = sum <= sizeLimitInBytes ? SpaceQuotaStatus.notInViolation() : new SpaceQuotaStatus(policy)`.
   - **`sum <= limit` (equality is allowed):** the table is in observance. If the table was in
     violation before, `updateTableQuota` writes the change (`QuotaObserverChore.java:316-332`) and
     re-enables a table that the DISABLE policy had disabled.
   - **`sum > limit`:** the target is "in violation with policy P". `updateTableQuota` writes the
     snapshot to `hbase:quota` (`TableSpaceQuotaSnapshotNotifier.transitionTable`,
     `TableSpaceQuotaSnapshotNotifier.java:39-47`). For DISABLE, it disables the table directly
     (`QuotaObserverChore.java:338-345`).
5. **RS enforcement.**
   - `SpaceQuotaRefresherChore.chore` (every 60 s) reads the snapshots from `hbase:quota`
     (`SpaceQuotaRefresherChore.java:75-150`). On a change from not-violating to violating it calls
     `enforceViolationPolicy` (`:108-112`, `RegionServerSpaceQuotaManager.java:158`).
   - Each write RPC then asks `getActiveEnforcements().getPolicyEnforcement(region).check(m)`:
     - multi/batch: `RSRpcServices.java:688, 694, 702, 710, 1064`
     - put: `:3089`
     - append/increment: `:754, :777`
   - With `NO_INSERTS`, `check` throws `SpaceLimitingException` for Put, Append and Increment
     (`NoInsertsViolationPolicyEnforcement.java:45-51`). That exception is a
     `DoNotRetryIOException` (`QuotaExceededException.java:27`), so the client fails at once.
   - `NO_WRITES` also rejects Deletes. `NO_WRITES_COMPACTIONS` also stops compactions
     (`RSRpcServices.java:1713`). `DISABLE` disables the table.
   - Bulk loads into any table that has a quota are refused when the files exceed limit − usage
     (`DefaultViolationPolicyEnforcement.java:60-76`, called at `RSRpcServices.java:2431-2440`).
6. **Overshoot and bypasses:**
   - **Detection lag:** usage keeps rising until the slowest path finishes, which is roughly
     (report period + observer period + refresher period). The default is about 180 s plus initial
     delays. Every write accepted in that window lands.
   - **Unflushed data:** data in the memstore is not counted until it is flushed, and it still flushes
     after rejection begins. Up to `hbase.hregion.memstore.flush.size` (128 MiB) per region can be
     added after the decision.
   - **Deletes under NO_INSERTS:** they are accepted and temporarily add tombstone bytes.
   - **Compactions:** these run during violation, except under NO_WRITES_COMPACTIONS. Their output is
     transiently in `.tmp` and their inputs go to `archive/`.
   - **Limbo rule:** a table with < 95 % of its regions reported is forced out of violation.
   - **Stale reports:** region reports older than 10 min are pruned.

**A4. Other consumers.** The quota does not control these, but they use the same disk:
- WAL files (`hbase.wal.dir` / `<rootdir>/WALs`, `oldWALs`).
- `<rootdir>/archive/` (compacted-away HFiles kept until `HFileCleaner` removes them; default TTL
  5 min). Archived files referenced by snapshots are counted only through the snapshot-size path.
- `.tmp` flush and compaction outputs.
- Local-FS `.crc` sidecar files, about 0.8 % of the data.
- HDFS replication (raw bytes = logical × replication).
- Memstore contents that have not yet been flushed.
- Other tables.
- `hbase:quota`, `hbase:meta`, and the master's procedure store (`MasterData`).
- Logs.

**A5. Evidence beyond the source.**
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestTableQuotaViolationStore.java:102-145`
  (`testTargetViolationState`) asserts that equality is "still in observance" and that +1 KiB is a
  violation.
- Existing mini-cluster tests in the same package (`TestSpaceQuotaBasicFunctioning`,
  `TestLowLatencySpaceQuotas`, and `SpaceQuotaHelperForTests.java:101-115` for the 1-second chore
  configuration) exercise enforcement.
- HBase Reference Guide, "Quotas" → "Space Quotas" (https://hbase.apache.org/book.html#quota),
  describes `set_quota TYPE => SPACE`, the four violation policies, and the need for
  `hbase.quota.enabled`. It applies to 2.x.
- JIRA HBASE-16961 "FileSystem Quotas" (https://issues.apache.org/jira/browse/HBASE-16961) is the
  umbrella for this feature. These links are cited for context only. No claim above depends on them
  beyond what the source shows.

## B. Verification solution

**B1. Claim under test.** With `hbase.quota.enabled=true` and a table space quota `LIMIT = L` with
policy `NO_INSERTS`:
- The master's computed usage (`sum`) crosses `L` and then Puts to the table are refused with
  `SpaceLimitingException`.
- The table's HFile bytes on disk stop at a value `U_final` with `L < U_final ≤ L + R·T_lag + B`.
  Here R is the client write rate, T_lag is the sum of the report, observer and refresher chore
  periods plus scheduling slack, and B is one flushed batch.
- `U_final` therefore scales with `L`, and without a quota (or with L far above the workload) the
  same workload grows without that stop.

The claim is wrong if Puts are never refused after `sum > L`, if `U_final` grows past that bound, or
if `U_final` does not move with `L`.

### B2. Unit tier

**B2a. Environment and build.**
- Toolchain: JDK 8 and Maven ≥ 3.5.
- Source: a private copy of the tag on local disk, for example `rsync -a <source>/ $W/hbase-2.6.7/`
  with `$W` on local disk with ≥ 20 GB free. Never build in the shared tree.
- Build: `cd $W/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: add one new file,
  `hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaCapS4.java` (JUnit 5,
  `@Tag(LargeTests.TAG)`, same package so it can use `SpaceQuotaHelperForTests`).
- Run: `mvn -pl hbase-server test -Dtest=TestSpaceQuotaCapS4 -Dhadoop.profile=3.0`. The surefire
  default heap is enough. The mini-cluster puts its data under `hbase-server/target/test-data/` inside
  the private copy.
- Step 0 boundary check (no new code):
  `mvn -pl hbase-server test -Dtest=TestTableQuotaViolationStore#testTargetViolationState -Dhadoop.profile=3.0`.

> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc82`; run folder `$B` =
> `/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1`. Source: `copy-source.sh pc82:$B/src`
> (the repository's `systems/hbase/source/`, `rel/2.6.7`). **No `mvn install`** (it would overwrite the node's shared `~/.m2`
> 2.6.7 artifacts, which the node build already installed; environment.md §3): the test file is copied into
> `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/` and runs from the copy. The class stays
> `@Tag(LargeTests.TAG)` as filed, but the default profile runs only the Small and Medium groups (`pom.xml:718-719,1685`), so the
> filed command would skip it. Run command: `mvn -B -pl hbase-server test -PrunLargeTests -Dtest=TestSpaceQuotaCapS4
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.timeout=2400` (Maven online, JDK 8, fork heap `-Xmx2200m` from
> `hbase-surefire.argLine`, `pom.xml:728,739`). `HBaseJupiterExtension` limits a LargeTests class to 13 min and a MediumTests
> class to 6 min (`HBaseJupiterExtension.java:85-87`); the five methods need about 8 min. Step 0 is
> `mvn -B -pl hbase-server test -Dtest='TestTableQuotaViolationStore#testTargetViolationState' -Dhadoop.profile=3.0
> -DfailIfNoTests=false` (a SmallTests class, default profile). Results are read from the surefire counts and the printed lines
> (`unit-lines.txt`, `harness/analyze.py`), never from Maven's exit code; the test asserts only set-up. Methods run in the
> filed order sync2MiB, sync8MiB, sync32MiB, free8MiB, noQuota (`@Order`). **The optional B2e step 4** (free8MiB again with
> 3000 ms chores) **is not run**: it is optional, needs a second mini cluster, and at ~1.3 s per batch a 1 s-vs-3 s lag
> difference is a few batches and quantised by batch, so it cannot separate cleanly; the lag dependence is tested by the cluster
> tier's 5 s vs 60 s profiles (B3b). B2g's row "overshoot not larger with 3 s periods" is therefore not evaluated. Scripts:
> `harness/unit-run.sh`, `harness/TestSpaceQuotaCapS4.java`.

**B2b. Knobs.**
- **Limit `L`**, as bytes passed to `QuotaSettingsFactory.limitTableSpace(tn, L, NO_INSERTS)`. Use
  {2 MiB = 2,097,152; 8 MiB = 8,388,608; 32 MiB = 33,554,432}, plus "no quota" as the control.
  Why these values: they span 16×, are a few batch sizes and above, and keep the run short.
- **Pacing mode**:
  - *sync*: after each batch, wait until the master's usage equals the actual HFile bytes, then give
    the RS policy refresher 3 s. This isolates the check from the lag.
  - *free-running*: sleep a fixed 1000 ms between batches and do not wait for the master. This
    measures the lag overshoot. Free-running is used only with L = 8 MiB.
- **Fixed configuration** (in `@BeforeAll`, before `startMiniCluster(1)`):
  - `SpaceQuotaHelperForTests.updateConfigForQuotas(conf)`, which sets `hbase.quota.enabled=true` and
    every quota chore period and delay to 1000 ms.
  - `conf.setInt("hbase.hstore.blockingStoreFiles", 1000)`, so that the many small flushes are never
    blocked.

**B2c. Workload.**
- **Table:** a new table per run, one family `f`, one region, created with
  `TEST_UTIL.createTable(tn, Bytes.toBytes("f"))`.
- **One batch:** 10 Puts, each with row key `String.format("%012d", i)` and one cell `f:q` holding
  102,400 random bytes (`new Random(42)`, so the data does not compress; no compression is
  configured). The batch is sent with `table.put(List)` and followed by `admin.flush(tn)`. Value
  bytes per batch are 1,024,000. The flushed HFile adds `b` ≈ 1.03–1.05 MB once key and HFile
  overhead (index, bloom, trailer) are included. `b` is measured per batch, not assumed.
- **Loop:** repeat until a batch is rejected or 48 batches (≈ 50 MB) have been written.
- **Arithmetic:**
  - L = 32 MiB needs ⌈33,554,432 / b⌉ ≈ 33 batches to cross, which is below 48, so the limit is
    reached in every quota run.
  - The no-quota control writes all 48 batches, which is above the largest L.

> **A2 (2026-12-08, stage-4 audit; workload, before any reading).** (1) Every table of both tiers is created with family `f`,
> `COMPRESSION => NONE`, `DATA_BLOCK_ENCODING => NONE`, **compactions disabled** and **`DisabledRegionSplitPolicy`**, instead of
> `TEST_UTIL.createTable(tn, Bytes.toBytes("f"))` / `create 'qt<L>', 'f'`. Why: B2h assumes one region and no split ("10 GB max
> file size"), but under the default `SteppingSplitPolicy` a table's only region splits at 2 × flush size = 256 MiB (the cluster
> runs at 512 MiB and the ~655 MB control pass it); the daughters hold reference files that `getHFilesSize` does not count
> (`HStore.java:1856-1859`) and the split parent is skipped (`FileSystemUtilizationChore.java:113-117`), which would reset the
> operand mid-run. With compactions enabled, ≥ 3 store files trigger minor compactions that rewrite the batch files (`.tmp`
> output, inputs moved to `archive/`) and change the operand by (new − old) (`HStore.java:1286-1321`), so `b` per batch would not
> be measurable; B2h's intent that only flushes change the size is kept by disabling them. Neither change touches the check or
> the definition of its operand. (2) Rows and values as filed (`%012d`, 102,400 `Random(42)` bytes; one RNG per test method).
> (3) The sync wait is `TEST_UTIL.waitFor(30000, 200, false, …)` (no exception on a timeout; the waited ms, or −1, is printed per
> row as `syncWaitMs`), and the synced row's snapshot is read right after the wait, before the 3 s sleep. (4) The FS walk skips
> `.tmp` and `*.crc` names under `<region>/f/` (the MiniDFS writes no `.crc` files).

**B2d. Observables and instruments.** After each batch the test logs one CSV row
`mode,L,batch,acceptedValueBytes,hfileBytes,usage,limit,inViolation,rejected`:
- `hfileBytes` = Σ over `TEST_UTIL.getHBaseCluster().getRegions(tn)` of Σ `store.getHFilesSize()`.
  This is the RS-side value that feeds `sum`.
- `usage`, `limit`, `inViolation` come from
  `(SpaceQuotaSnapshot) admin.getCurrentSpaceQuotaSnapshot(tn)`. This is the master's
  `SpaceQuotaSnapshot(status, sum, sizeLimitInBytes)` built at `TableQuotaSnapshotStore.java:108`, so
  `usage` is the check's `sum` and `limit` its `sizeLimitInBytes`.
- `rejected` is true when `table.put` throws an `IOException` whose `StringUtils.stringifyException`
  contains `NO_INSERTS` or `SpaceLimitingException`.
- **Final on-disk bytes:** after the loop, wait 5 s, call `admin.flush(tn)`, then log
  - `hfileBytes`, and
  - the filesystem size of the table's family directories: `FileSystem` walk of
    `CommonFSUtils.getTableDir(rootDir, tn)`, summing `FileStatus.getLen()` for files under `*/f/*`
    and excluding `.tmp` and `.crc`.
- **Not directly observable:** the RS's in-memory `ActivePolicyEnforcement` timing. Infer it from
  the first rejected batch. The snapshot-size term is 0 because no snapshot is taken. Assert this
  with `QuotaTableUtil.getObservedSnapshotSizes` returning nothing, or by logging
  `usage == hfileBytes` while in sync.

**B2e. Procedure.**
1. **Step 0:** run the existing `TestTableQuotaViolationStore#testTargetViolationState` command from
   B2a. It must pass: equality is observance and L + 1 KiB is a violation.
2. Write `TestSpaceQuotaCapS4` with:
   - `@BeforeAll` as in B2b.
   - A helper `runCap(String name, long L /* <=0: no quota */, boolean sync)` implementing B2c and B2d.
     In sync mode, after each accepted batch it calls
     `TEST_UTIL.waitFor(30000, 200, () -> { SpaceQuotaSnapshot s = (SpaceQuotaSnapshot) admin.getCurrentSpaceQuotaSnapshot(tn); return s != null && s.getUsage() == hfileBytes(tn); })`
     and then `Thread.sleep(3000)`. In free-running mode it does `Thread.sleep(1000)` per batch.
   - Five `@Test` methods:
     - `sync2MiB` (L = 2,097,152, sync)
     - `sync8MiB` (L = 8,388,608, sync)
     - `sync32MiB` (L = 33,554,432, sync)
     - `free8MiB` (L = 8,388,608, free-running)
     - `noQuota` (no `setQuota`, sync wait replaced by a 3 s sleep, 48 batches)
   - Each method creates its own table and, at the end, calls
     `admin.setQuota(QuotaSettingsFactory.removeTableSpaceLimit(tn))`, `disableTable` and
     `deleteTable`.
   - `@AfterAll` calls `TEST_UTIL.shutdownMiniCluster()`.
3. Run `mvn -pl hbase-server test -Dtest=TestSpaceQuotaCapS4 -Dhadoop.profile=3.0` and keep
   `hbase-server/target/surefire-reports/*TestSpaceQuotaCapS4*-output.txt` (the CSV rows).
4. Optionally, to vary the period: rerun only `free8MiB` with every chore period set to 3000 ms
   instead of 1000 ms.

**B2f. Predictions.**

*Sync mode.* Rejection comes at the first batch after `usage` first exceeds L. Accepted batches
k = ⌊L / b⌋ + 1, and `U_final = hfileBytes` satisfies L < U_final ≤ L + b. With b ≈ 1.04 MB:

| L | Accepted batches k | U_final |
|---|---|---|
| 2 MiB | 3 | ≈ 3.1 MB |
| 8 MiB | 9 | ≈ 9.4 MB |
| 32 MiB | 33 | ≈ 34.3 MB |

The exact k follows from the measured b. `U_final / L` is between 1.0 and 1.5 for 2 MiB, and between
1.0 and 1.05 for 32 MiB. While `usage ≤ L`, `inViolation` is false. On the first row with
`usage > L` it is true. `usage == hfileBytes` on every synced row.

*Free-running (1 s chores, about 1 batch/s).* Rejection occurs, with L < U_final ≤ L + 6·b
(≈ L + 6.3 MB). Overshoot = U_final − L is ≥ that of `sync8MiB`. The 3000 ms rerun has a larger
overshoot, ≤ L + 12·b.

*No quota.* All 48 batches are accepted, and `hfileBytes ≈ 48·b ≈ 50 MB`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `inViolation` flips exactly when `usage > L`, the next Put is rejected with NO_INSERTS, and U_final lies in (L, L+b] for all three L | Claim confirmed at the mechanism level. The check caps the table's HFile bytes at one-batch granularity. |
| U_final scales with L, roughly 3 / 9 / 33 batches | The cap follows the knob. |
| No-quota control reaches ≈ 48·b with no rejection | The quota caused the stop, not the workload or environment. |
| `usage > L` and `inViolation=true`, but Puts keep succeeding beyond 30 s | Claim wrong at the enforcement step (the RS refresher or `check` did not apply the policy). |
| `inViolation` stays false although `usage > L` | Check wrong, or the table is filtered into limbo (look for the "Filtering … regions were reported" trace). |
| `usage` ≠ `hfileBytes` persistently | The operand does not track disk, so the claim's link from `sum` to disk fails. |
| Free-running overshoot > L + 6·b, or overshoot not larger with 3 s periods | The lag model is wrong. The cap is still present but less bounded than stated. |
| Rejection with `usage ≤ L` | Some other limit (for example an RPC quota or cell-size check) is acting. Check the exception message. |

> **A3 (2026-12-08, stage-4 audit; retained copies, frozen bands and verdict words, before any reading).** *Every byte source of
> the observed quantities* (pinned source): the operand `sum` = Σ `StoreFileReader.length()` of the region's HFiles
> (`StoreUtils.java:191-194`), i.e. exactly the HFile lengths, plus snapshot sizes (0: no snapshot is taken). One flushed batch
> file holds 10 cells of 102,400 B value plus ~40 B of key, lengths, tags length and mvcc each; one data block per cell (a cell is
> larger than the 64 KiB block) with a 33 B header and a 4 B checksum per 16 KiB; the root data index, a ROW bloom chunk (≥ 1 KiB
> after folding), file info and the 4,096 B v3 trailer (`FixedFileTrailer.java:159`). So b ≈ 1,031,000 B, and the band is
> b ∈ [1,024,000, 1,048,576): an allowance of 24.5 KB over the value bytes, ≈ 2.7 × the estimated ~9 KB overhead. A flush raises
> the RS size store by the file size at once (`HRegion.java:3022-3030`); the FS chore (1 s here) resets it to the absolute value
> (`FileSystemUtilizationChore.java:124`), so a chore that reads the new file between the commit and the increment counts it twice
> until its next run (≤ 1 s): the sync wait therefore waits for equality, and the final readings are taken ≥ 5 s after the last
> flush. Not in `sum` and not in the measured bytes: the WAL copy of every Put, the flush's `.tmp` file (renamed at commit), the
> memstore (empty after each flush; a rejected batch never enters it), `archive/` (nothing is compacted). No heap quantity is
> banded, so no JVM warm-up arm is needed. Resolution: every byte reading is an exact integer (store sizes, MiniDFS `getLen`, the
> Master snapshot); times in ms.
> *Consequence of b ∈ [1,024,000, 1 MiB):* ⌊L/b⌋ + 1 = **3 / 9 / 33** accepted batches for L = 2 / 8 / 32 MiB for every b in the
> range (32 × 1,048,575 < 32 MiB and 33 × 1,024,000 > 32 MiB), which is B2f's table.
> *Frozen bands.* Sync arms (L = 2, 8, 32 MiB): **U1** exactly one batch is rejected; it is batch k + 1 (k = accepted batches),
> its `stringifyException` contains `NO_INSERTS` or `SpaceLimitingException`, and the synced row of batch k is the first with
> `usage > L`. **U2** L < U_final ≤ L + b_last (U_final = final `hfileBytes`; b_last = the last accepted batch's increment).
> **U3** `inViolation` == (`usage > L`) on every synced accepted row. **U4** `usage == hfileBytes` on every synced accepted row,
> with no sync-wait timeout. **U5** final FS-walk bytes == final `hfileBytes` within 0.1 % (both are file lengths; the allowance
> covers no known effect). **U6** k = 3 / 9 / 33. Free-running (L = 8 MiB): **F1** a batch before 48 is rejected with the quota
> text; **F2** L < U_final ≤ L + 6·b̄ (b̄ = U_final / k_free); **F3** U_final − L ≥ that of `sync8MiB`. No quota: **C1** all 48
> batches accepted, none rejected; **C2** final `hfileBytes` ≥ 48 × 1,024,000 B (every accepted value byte on disk, above every L)
> and FS walk == `hfileBytes` within 0.1 %. Step 0: **S0** surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` for
> `TestTableQuotaViolationStore`. **Recorded only** (the claim does not need them): per-batch b, sync wait times, the free run's
> usage/inViolation per row, U_final/L (implied by U2 and U6).
> *Verdict words for B2g.* **Confirmed — caps**: S0, U1–U6 for all three L, F1–F3, C1–C2 (rows 1–3). **Refuted — does not cap**:
> with C1 holding, a sync arm reaches 48 batches without a rejection although its rows show `usage > L` (row 4, or row 5 with no
> enforcement), or k is the same for all three L (U_final does not move with L). **Partial** (does not settle; the cap acts but
> the mechanism or the bound differs from the trace): a rejection, but U2 or F2 missed (the cap is less bounded than stated);
> U3 failed with enforcement (row 5); U4 or U5 failed (row 6); a rejection while `usage ≤ L` or without the quota text (row 8);
> S0 failed; or any other band missed. **Invalid**: C1 fails (the workload stops by itself). **Not confirmed**: the class cannot
> run.

**B2h. Controls.**
- The no-quota run checks that the workload and environment do not stop by themselves.
- Step 0 isolates the comparison itself.
- One region, no splits (10 GB max file size), and the blocking-store-files limit raised rule out
  write blocking as the cause of a stall.
- Checking the exception text for `NO_INSERTS` attributes the rejection to this quota.
- `usage == hfileBytes` ties the operand to the measured disk quantity.
- The free-running 1 s versus 3 s comparison ties the overshoot to the chore lag.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 4 GB free RAM and a local disk with ≥ 5 GB free. Let `$RUN` be a
  fresh directory on it, for example `/mydata/<user>-s4-spacequota`.
- **Build** in the private copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`, so that `HB=$RUN/hbase-2.6.7`.
- **Mode:** standalone, meaning one JVM running HMaster, a RegionServer and ZooKeeper, with the
  `hbase.rootdir` on the local filesystem. Both the master chore and the RS chores are real daemon
  code paths. Over the local FS, logical HFile length equals file size.
- **`$HB/conf/hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
- **`$HB/conf/hbase-site.xml`** (all properties; restart needed for each change):
  - `hbase.cluster.distributed` = `false`
  - `hbase.rootdir` = `file://$RUN/root`
  - `hbase.tmp.dir` = `$RUN/tmp`
  - `hbase.zookeeper.property.dataDir` = `$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce` = `false`
  - `hbase.quota.enabled` = `true`
  - `hbase.hstore.blockingStoreFiles` = `1000`
  - Chore periods (the "fast" profile):
    - `hbase.regionserver.quotas.region.size.reporting.chore.period` = `5000`
    - `hbase.master.quotas.observer.chore.period` = `5000`
    - `hbase.regionserver.quotas.policy.refresher.chore.period` = `5000`
    - the matching `.delay` keys = `5000`
  - Leave `hbase.regionserver.quotas.fs.utilization.chore.period` at the default 300000. The flush
    hook keeps the size current.
- **Ports:** defaults (master UI 16010, ZK 2181). Check before starting that they are free:
  `ss -ltn | grep -E ':(16000|16010|16020|16030|2181)\b'`.

**B3b. Knobs.**
- **Limit `L`** (online, set from the shell): {32 MiB, 128 MiB, 512 MiB}, a 16× span, plus a
  no-quota control. Example:
  `set_quota TYPE => SPACE, TABLE => 'qtL', LIMIT => '128M', POLICY => NO_INSERTS`.
- **Chore-period profile** (restart required): "fast" (5000 ms, as above) for the three L values, and
  "default" (remove the six period and delay properties: 60 s periods, 15–30 s delays) for one rerun
  with L = 128 MiB. This shows the overshoot follows the lag, not the limit.

**B3c. Workload.**
- Driver: the JRuby client `$RUN/writer.rb`, run with `$HB/bin/hbase shell -n $RUN/writer.rb`.
  Environment variables: `TBL`, `MAX_BATCHES`, `PERIOD_S`.
- Each batch is 40 Puts of 102,400 random bytes to `f:q` with row `%012d`, which is 4,096,000 value
  bytes, then `admin.flush`, then a sleep so that one batch starts every `PERIOD_S = 4` s. The rate is
  R ≈ 1 MB/s.
- The script prints `ts,batch,acceptedBytes,status` per batch and exits on the first exception whose
  text contains `NO_INSERTS` or `SpaceLimitingException`, printing it:

```ruby
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
tn = TableName.valueOf(ENV['TBL']); maxb = ENV['MAX_BATCHES'].to_i; per = ENV['PERIOD_S'].to_f
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
table = conn.getTable(tn); admin = conn.getAdmin; rnd = java.util.Random.new(42); row = 0
fam = Bytes.toBytes('f'); q = Bytes.toBytes('q')
(1..maxb).each do |b|
  t0 = Time.now; list = java.util.ArrayList.new
  40.times { v = Java::byte[102400].new; rnd.nextBytes(v)
             p = Put.new(Bytes.toBytes(format('%012d', row))); p.addColumn(fam, q, v); list.add(p); row += 1 }
  begin
    table.put(list); admin.flush(tn)
    puts "#{Time.now.to_f},#{b},#{b * 4096000},ok"
  rescue Java::JavaLang::Exception => e
    puts "#{Time.now.to_f},#{b},#{(b - 1) * 4096000},REJECTED #{e.toString[0, 300]}"; break
  end
  s = per - (Time.now - t0); sleep(s) if s > 0
end
table.close; conn.close
```

- **Sizes:**
  - `MAX_BATCHES = 200` (≈ 819 MB of values). This exceeds 512 MiB plus any predicted overshoot, so
    the limit is reachable for every L.
  - The no-quota control uses `MAX_BATCHES = 160` (≈ 655 MB). That is above 512 MiB and fits the disk
    budget.
  - Durations at 4 s per batch: about 40 s for L = 32 MiB, 2.2 min for 128 MiB, 8.5 min for 512 MiB,
    and 11 min for the control.

> **A4 (2026-12-08, stage-4 audit; runbook only, B3f/B3g unchanged by it).** **No build** (B3a's `mvn clean install` and
> `assembly` would overwrite the node's shared `~/.m2` artifacts): the node's built distribution is copied,
> `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $B/cluster/hbase-2.6.7` (= `$HB`; environment.md §3–4). `$RUN` = `$B/cluster/run`
> (`$B/cluster/instcheck` for the pre-freeze check). `HBASE_CONF_DIR=$RUN/conf`: a copy of the shipped `conf/` whose
> `hbase-site.xml` holds exactly B3a's properties for the profile, rewritten at every start; `hbase-env.sh` gets B3a's three
> exports; `JAVA_HOME` = JDK 8; `hadoop` off `PATH`; `ulimit -n 65536` in the starting shell (the node's soft limit is 1024; the
> control holds ~160 HFiles next to ~270 jars). `log4j2.properties`: `org.apache.hadoop.hbase.quotas` at DEBUG,
> `QuotaObserverChore` and `RegionServerSpaceQuotaManager` at TRACE (each chore's region sizes and target state, the decision, the
> RS enforcement), and the layout's `%.1000m` cut widened to `%.8000m`. Standalone `start-hbase.sh` starts the one master JVM;
> after `stop-hbase.sh` the script waits for the JVM pid itself (measure-lib `wait-exit`). Tables (A2 descriptor): `qt32m`,
> `qt128m`, `qt512m`, `qtnone`, `qt128d`. B3e step 3.3: 15 s after `set_quota`, one `list_quota_snapshots` (recorded). The
> writer runs as `TBL=… MAX_BATCHES=… PERIOD_S=4 $HB/bin/hbase shell -n $RUN/writer.rb < /dev/null`, `writer.rb` byte-identical
> to B3c; the shell echoes the script's source lines, so only printed lines matching `^<epoch>,<batch>,<bytes>,(ok|REJECTED)` are
> parsed. B3d's sampler runs every 2 s (data bytes exactly as filed; secondary: all table files including `.crc`/`.tmp`,
> `archive/`, `WALs`, `oldWALs`, `df`) and reads the Master JMX quota tag in the same loop; that JMX read replaces the 5 s
> `list_quota_snapshots` sampler (B3d's named alternative; one shell start takes several seconds). The JMX attribute is
> `tag.tableSpaceQuotaOverview`, value `[{table=<t>, usage=<n>, limit=<m>}]` (a metrics2 tag, not JSON). B3e step 3.6: after the
> writer exits, sampling continues 60 s (**150 s in the default-profile run**: the last report reaches the Master after up to one
> report and one observer period, 120 s, plus the 10 s JMX cache), then `flush`, then the final reading (data bytes, JMX,
> `list_quota_snapshots`). B3e step 5.2: the default profile omits the six period/delay properties (60 s periods; delays 30 s
> report, 15 s observer, 15 s refresher). Script: `harness/cluster-run.sh`. B4 cleanup: after the copies, the run folders' `root`,
> `tmp`, `zk`, the distribution copy and the source copy are deleted; logs, conf and small readings stay.

**B3d. Observables and instruments.**
- **Actual disk use of the table (primary).** A sampler running every 2 s writes to `$RUN/du-<tbl>.csv`:

```
while :; do
  b=$(find $RUN/root/data/default/$TBL -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '*.crc' -printf '%s\n' 2>/dev/null | awk '{s+=$1} END{print s+0}')
  echo "$(date +%s.%N),$b"
  sleep 2
done
```

  As a secondary value, record total bytes including `.crc`, `.tmp` and `$RUN/root/archive`, and
  `du -sb $RUN/root/WALs $RUN/root/oldWALs`.
- **The check's operands**, sampled every 5 s:
  `echo "list_quota_snapshots" | $HB/bin/hbase shell -n`, which gives the TABLE, USAGE, LIMIT and
  IN_VIOLATION columns from the master's snapshot. Alternatively use the master JMX:
  `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas'`, attributes
  `tableSpaceQuotaOverview` (JSON usage/limit per table) and `numTablesInQuotaViolation`.
- **RS side:** `list_quota_snapshots` from the RS view is not separate in standalone. Use the
  writer's first `REJECTED` timestamp as the moment the RS enforces.
- **Not directly observable:** memstore bytes that have not been flushed. They are about 0 here
  because each batch is flushed.

**B3e. Procedure.**
1. Build and extract (B3a), write the config files and `writer.rb`, then run
   `mkdir -p $RUN/{root,tmp,zk,logs,pids}`.
2. Run `$HB/bin/start-hbase.sh`. Wait until `echo status | $HB/bin/hbase shell -n` reports 1 live
   server, then run `jps` (expect `HMaster`).
3. For each L in {32M, 128M, 512M}, with the fast profile:
   1. `create 'qt<L>', 'f'`
   2. `set_quota TYPE => SPACE, TABLE => 'qt<L>', LIMIT => '<L>', POLICY => NO_INSERTS`
   3. Wait 15 s until `list_quota_snapshots` shows the table. Usage stays 0 until the first report;
      it may not appear before data exists, which is acceptable.
   4. Start the du sampler and the quota sampler in the background.
   5. Run `TBL=qt<L> MAX_BATCHES=200 PERIOD_S=4 $HB/bin/hbase shell -n $RUN/writer.rb | tee $RUN/w-qt<L>.csv`.
   6. After it exits, keep sampling 60 s more. Run `flush 'qt<L>'` and take a final du sample.
   7. Stop the samplers.
   8. Run `set_quota TYPE => SPACE, TABLE => 'qt<L>', LIMIT => NONE`, then `disable` and `drop` the
      table.
4. **Control:** `create 'qtnone','f'`, no quota, `MAX_BATCHES=160`, same sampling. Then drop it.
5. **Lag knob:**
   1. `$HB/bin/stop-hbase.sh`, then confirm with `jps` that nothing is left.
   2. Remove the six period and delay properties and run `start-hbase.sh` again.
   3. Repeat step 3 for L = 128M only, with table `qt128d`.
6. Finally run `stop-hbase.sh`, confirm with `jps` that no `HMaster` or `HRegionServer` is left, and
   archive `$RUN/*.csv` and `$RUN/logs`.

**B3f. Predictions.** Let b ≈ 4.1–4.2 MB be the flushed size per batch, R ≈ 1.03 MB/s, and
T_lag = report + observer + refresher periods + slack.

*Fast profile* (T_lag ≈ 15 s + up to 5 s slack ≈ 20 s): the writer ends with `REJECTED … NO_INSERTS`,
and the final data bytes satisfy L < U_final ≤ L + R·20 s + b ≈ L + 25 MB.

| L | U_final upper bound | Last accepted batch (≈ L/b + up to 5) |
|---|---|---|
| 32 MiB | ≤ 58 MB | about batch 9–14 |
| 128 MiB | ≤ 160 MB | about batch 33–38 |
| 512 MiB | ≤ 562 MB | about batch 129–134 |

- The overshoot U_final − L is about the same across the three L values; it does not scale with L.
- `list_quota_snapshots` shows `IN_VIOLATION=true` within ≤ 10 s after USAGE first exceeds LIMIT.
- At the end, USAGE ≈ du data bytes (within 1 %).

*Default profile, L = 128 MiB* (T_lag up to about 180 s + initial delays): still rejected, with
U_final ≤ L + R·200 s + b ≈ 134 + 210 MB ≈ 345 MB. The overshoot is clearly larger than the fast
profile's for the same L, typically 60–200 MB.

*No-quota control:* all 160 batches are accepted, and the data bytes reach ≈ 160·b ≈ 660 MB.

*WALs and archive:* these grow outside the quota (A4) and are not bounded by L.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Writer rejected with NO_INSERTS, U_final ∈ (L, L+25 MB] for all three L, and the control reaches ≈ 660 MB | Claim confirmed: the quota caps the table's on-disk HFile bytes, with a bounded overshoot. |
| U_final tracks L (≈ 34–58 / 134–160 / 537–562 MB) | The cap follows the knob. |
| Overshoot under the default profile ≫ the fast profile at the same L | The overshoot is lag-driven, as traced (A3 step 6). |
| `IN_VIOLATION=true` but the writer keeps succeeding for > 2 refresher periods | Claim wrong: the RS does not enforce. |
| USAGE > LIMIT but `IN_VIOLATION=false` for > 2 observer periods | Check not applied (limbo filter or chore not running). Inspect the master log. |
| U_final > L + 25 MB (fast profile) with rejection | The cap binds but more loosely than predicted. Report the measured overshoot against R·T_lag. |
| USAGE persistently ≠ du data bytes (> 5 %) | The operand does not track the actual disk. The claim's link fails. |
| Control also stops early | An environmental limit (disk full, blocking) is acting. The quota runs are not interpretable. |

> **A5 (2026-12-08, stage-4 audit; retained copies, frozen bands and verdict words, before any reading).** *Byte sources:* the
> data bytes H (HFiles under `<table>/<region>/f/` without `.tmp`/`.crc`, B3d) are exactly `sum` once the last flush is reported
> (A3). One cluster batch file: 40 cells × ~102,440 B plus ~13 KB (40 block headers and checksums, index, bloom, file info, the
> 4 KiB trailer) ≈ 4.11 MB, so b ∈ [4,096,000, 4 MiB). Outside H and outside `sum`: WALs/oldWALs (every Put once more), `.crc`
> sidecars if the local file system writes them, the flush's `.tmp` file, the memstore (empty after each flush), `archive/` (no
> compactions), other tables. With the FS chore at its default 300 s, a FS-chore run that reads a just-committed file before the
> flush's increment would count it twice until its next run; that can only move the decision one batch earlier, and it is not
> allowed for (it would show as a K2 lower-bound or K4 failure). JMX values are cached up to 10 s; after the 60 s (150 s) quiet
> wait the reading is current. Resolution: bytes exact; writer times ms (epoch); Master log ms (UTC: node and JVM zone `Etc/UTC`).
> *Frozen bands, fast profile, L ∈ {32 MiB, 128 MiB, 512 MiB} (33,554,432 / 134,217,728 / 536,870,912 B):* **K1** the writer
> prints a `REJECTED` line containing `NO_INSERTS` or `SpaceLimitingException` before batch 200. **K2** L < U_final ≤ L +
> 25,000,000 B (U_final = final data bytes after the wait and the flush; B3f's 58 / 160 / 562 MB); this common bound is the test
> of "the overshoot is about the same and does not scale with L" (a proportional overshoot of 5 % would exceed it at 512 MiB).
> **K3** final Master JMX usage within 1 % of U_final. **K4** every `QuotaObserverChore` decision for the table follows the traced
> check: for each `Processing <t> with current=…, target=…` line, target `inViolation=true` iff the table's region sum in the
> preceding `Using N region space use reports` line is > L (no report = 0), and at least one in-violation chore exists (B3g rows
> 1 and 5). **K5** every `ok` line's time ≤ the first `<t> moved into violation` time + 2 refresher periods (10 s) + 2 s (the
> `ok` is printed after the put and its flush) (B3g row 4). *Control (`qtnone`, 160 batches):* **KC1** 160 `ok` lines and no
> `REJECTED`; **KC2** U_final ≥ 160 × 4,096,000 = 655,360,000 B. *Default profile, L = 128 MiB (`qt128d`):* **KD1** as K1;
> **KD2** L < U_final ≤ 345,000,000 B (B3f); **KD3** U_final − L > 2 × (U_final − L) of `qt128m` (B3f "clearly larger" and B3g
> "≫", made numeric); **KD4** as K4 on the default-profile Master log; **KD5** as K5 with 60 s refresher periods (decision +
> 122 s). **Recorded only:** the last accepted batch (B3f's "about batch 9–14 / 33–38 / 129–134"), the time from the first
> sample with data bytes > L to the Master decision (B3f's "≤ 10 s"), every `list_quota_snapshots` output, the default run's JMX
> usage, the RS enforcement time, WAL/oldWALs/archive/`.crc` sizes, `df`.
> *Verdict words for B3g.* **Confirmed — caps**: K1–K5 for all three L, KC1–KC2, KD1–KD5 (rows 1–3). **Refuted — does not
> cap**: with KC1 holding, no rejection and the writer reaches 200 batches with the Master in violation, or K5/KD5 failed with
> batches still accepted more than 2 refresher periods after the decision (row 4), or U_final does not move with L.
> **Partial** (does not settle): a rejection but U_final above the K2/KD2 bound (row 6: binds more loosely than predicted); K3
> missed (row 7 when > 5 %); K4/KD4 missed while Puts are refused (row 5); KD3 missed (overshoot not lag-driven); or any other band
> missed. **Invalid**: KC1 fails (row 8: the control stops early). **Not confirmed**: the tier cannot run.

**B3h. Controls.**
- The no-quota table shows the workload can push usage far past every L.
- Rejection text containing `NO_INSERTS` (not `RegionTooBusyException` or "disk full") attributes the
  stop to this quota.
- The du sampler excludes `.tmp`, `.crc` and `archive`, so it measures exactly what `sum` counts. The
  secondary totals show what is outside the quota.
- The default-profile rerun ties the overshoot to the chore lag.
- `df $RUN` before and after rules out the disk itself filling up.

**B4. Risks and cleanup.**
- **Disk:**
  - The unit tier uses less than 500 MB under the private copy's `target/test-data`.
  - The cluster tier uses at most about 1.5 GB under `$RUN` (data, archive before the cleaner TTL,
    WALs and `.crc`).
  - Check `df -h $RUN` before starting, and never point anything at shared storage.
- **Ports:** 2181, 16000, 16010, 16020 and 16030 must be free. Use one run per host at a time.
- **Leftover processes:**
  - After the unit tier, `jps` must show no surefire JVM left.
  - After the cluster tier, `$HB/bin/stop-hbase.sh` must leave no `HMaster`, `HRegionServer` or
    `HQuorumPeer` in `jps`. Kill a leftover with `kill <pid>`, escalating to `kill -9` only if it
    does not exit.
  - Kill the background samplers with `kill %1 %2`, or by PID.
- **Cleanup:** after you copy the CSVs and logs, run `rm -rf $RUN/root $RUN/tmp $RUN/zk`.
  `mvn clean` in the private copy, or delete the copy.
- **Policy choice:** do not use the `DISABLE` policy on a shared cluster. It is not needed here.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableQuotaSnapshotStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaObserverChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/FileSystemUtilizationChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionSizeReportingChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaRefresherChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SnapshotQuotaObserverChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableSpaceQuotaSnapshotNotifier.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionServerSpaceQuotaManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/MasterQuotaManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitingException.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/NoInsertsViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DefaultViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/*ViolationPolicyEnforcement.java (check methods, via grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (3015-3035)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (1280-1322, 1856-1860)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java (185-205)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (1405-1440, 2405-2420)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (680-715, 2775-2790, 3080-3092, grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (1295-1305)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (2425-2447)
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitSettings.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaSettingsFactory.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaSnapshot.java (equals)
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaExceededException.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaTableUtil.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java, HBaseAdmin.java (getCurrentSpaceQuotaSnapshot)
hbase-protocol-shaded/src/main/protobuf/Quota.proto
hbase-shell/src/main/ruby/hbase/quotas.rb (grep); hbase-shell/src/main/ruby/shell/commands/ (listing)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterQuotaSource.java
hbase-common/src/main/resources/hbase-default.xml (grep)
conf/hbase-site.xml
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep; not used)
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestTableQuotaViolationStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestLowLatencySpaceQuotas.java
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/SpaceQuotaHelperForTests.java
https://hbase.apache.org/book.html#quota (cited, not fetched in this session)
https://issues.apache.org/jira/browse/HBASE-16961 (cited, not fetched in this session)

## D. Stage-4 feedback

**2026-12-09 (stage 4, run 1, node `pc82`).** Results: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md`.
Design audited and amended A1–A5 (2026-12-08, before any reading; frozen sha256
`f650be2138e16468f313f8c93348886f40bce4849a3e09f220087d93115334a2`). **Unit: Confirmed — caps** (B2g rows 1–3: k = 3 / 9 / 33
at L = 2 / 8 / 32 MiB, U_final = L + 993,583 / 883,597 / 443,673 B ≤ one batch, free-running overshoot 1.86 batches, control
48 batches unrefused). **Cluster: Confirmed — caps** (B3g rows 1–3: NO_INSERTS rejection at 32 / 128 / 512 MiB with U_final =
L + 11.6 / 9.5 / 9.3 MB under 5 s chores, Master usage = on-disk HFile bytes, control 657 MB unrefused; default 60 s chores
overshoot 149.1 MB = 111 % of L). Effect: caps. **Outcome class: true positive** (strict = lenient). No run 2. Left for stage 3:
R6 (no `mvn install`/assembly in a design run; B2g rows for "control stops early" and "rejected without quota text") and R7 (the
bypass paths of A3 step 6 are not exercised).
