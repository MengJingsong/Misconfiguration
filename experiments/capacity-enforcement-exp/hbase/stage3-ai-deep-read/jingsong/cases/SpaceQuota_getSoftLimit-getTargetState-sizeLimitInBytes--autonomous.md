# SpaceQuota_getSoftLimit — verification solution  <!-- file: cases/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`NamespaceQuotaSnapshotStore.java:92`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NamespaceQuotaSnapshotStore.java#L92) — `SpaceQuotaStatus status = sum <= sizeLimitInBytes ? notInViolation() : new SpaceQuotaStatus(policy)` in `getTargetState` |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The namespace space quota (`soft_limit` of a `SpaceQuota`) is compared with the summed HFile bytes of every region in the namespace (plus snapshot-only bytes), and once the sum is over the limit the RegionServers reject Put/Append/Increment (and bulk loads), so the namespace's HFile bytes on the filesystem stop growing just above the limit. It is a reactive soft cap: overshoot = write rate × detection lag (flush + report + observer + refresher chores), and WALs, memstore, HDFS replicas and the archive are not counted. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name:** `SpaceQuota_getSoftLimit`, the per-namespace space limit in bytes. It is not a configuration key or a constant. It is a value stored in the `hbase:quota` table and read back at runtime through the protobuf accessor `SpaceQuota.getSoftLimit()`, which supplies `sizeLimitInBytes` at
  `NamespaceQuotaSnapshotStore.java:84`. Related names along the same path:
  - the proto field `soft_limit`, declared at [`Quota.proto:108`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-protocol-shaded/src/main/protobuf/Quota.proto#L108) (`optional uint64 soft_limit = 1; // The limit of bytes for this quota`), inside `message SpaceQuota` (`Quota.proto:107-111`);
  - the public API parameter `sizeLimit` of `QuotaSettingsFactory.limitNamespaceSpace(String namespace, long sizeLimit, SpaceViolationPolicy)` (`hbase-client/.../quotas/QuotaSettingsFactory.java:558-560`), which builds `SpaceQuota.newBuilder().setSoftLimit(sizeLimit)` (`hbase-client/.../quotas/SpaceLimitSettings.java:54-57, 88-90`);
  - the shell argument `LIMIT` of `set_quota TYPE => SPACE, NAMESPACE => '<ns>', LIMIT => '<size>', POLICY => <policy>` (`hbase-shell/src/main/ruby/shell/commands/set_quota.rb:92-120`; parsing in `hbase-shell/src/main/ruby/hbase/quotas.rb:238-263`).
- **Kind:** runtime-queried limit (a per-namespace quota record, not a `*-site.xml` key). There is no `hbase-default.xml` entry.
- **Unit:** bytes. The shell accepts `B/K/M/G/T/P` suffixes as powers of 1024 (`quotas.rb:386-442`: `k` = `<<10`, `m` = `<<20`, `g` = `<<30`).
- **Default:** none. A namespace with no `SPACE` quota record is never checked (`getSpaceQuota` returns null, `NamespaceQuotaSnapshotStore.java:58-64`; the observer skips it, `QuotaObserverChore.java:281-288`). Validation: the Java API rejects a negative value (`SpaceLimitSettings.java:231-233`) and the shell rejects a value ≤ 0 (`quotas.rb:247-249`).
- **How it is set:** `set_quota` in `hbase shell`, or `Admin.setQuota(QuotaSettingsFactory.limitNamespaceSpace(...))`. Removal: `LIMIT => NONE` (`set_quota.rb:117-120`). The change is **online**. It is written to `hbase:quota`, and the Master's `QuotaObserverChore` reads it again on every run (`QuotaObserverChore.java:475-509`, `NamespaceQuotaSnapshotStore.java:69-71`). No restart is needed.
- **Prerequisite key:** `hbase.quota.enabled` (`QuotaUtil.java:70-71`, `hbase-server/.../quotas/QuotaUtil.java`, default `false`, read at `:120-121`). With it false, the Master never schedules the observer chore (`HMaster.java:1299-1308`), and the RegionServer neither starts its space-quota chores (`RegionServerSpaceQuotaManager.java:79-95`) nor the filesystem-utilization chore (`HRegionServer.java:2408-2409`). Changing it needs a restart of the Master and the RegionServers.
- **Which process reads it:** the HMaster (`QuotaObserverChore` → `NamespaceQuotaSnapshotStore.getTargetState`). The RegionServers only see the resulting per-table `SpaceQuotaSnapshot` rows in `hbase:quota`.
- **Other inputs to the same decision** (all are restart-only `hbase-site.xml` keys that set the detection lag): `hbase.regionserver.quotas.region.size.reporting.chore.period` (default 60 000 ms, `RegionSizeReportingChore.java:43-49`), `hbase.master.quotas.observer.chore.period` (60 000 ms, `QuotaObserverChore.java:58-62`), `hbase.regionserver.quotas.policy.refresher.chore.period` (60 000 ms, `SpaceQuotaRefresherChore.java:46-52`), `hbase.regionserver.quotas.fs.utilization.chore.period` (300 000 ms, `FileSystemUtilizationChore.java:44-58`), `hbase.master.quotas.snapshot.chore.period` (300 000 ms, `SnapshotQuotaObserverChore.java:56-60`), `hbase.master.quotas.observer.report.percent` (0.95, `QuotaObserverChore.java:68-70`), and `hbase.master.quotas.region.report.retention.millis` (600 000 ms, `QuotaObserverChore.java:72-74`). None of these keys is in `hbase-default.xml`, so the Java constants are the defaults.

**A2. What it caps.** Disk: the **logical bytes of the HFiles** of all tables in the namespace, under `hbase.rootdir/data/<ns>/<table>/<region>/<family>/`, plus the bytes held only by the namespace's snapshots. The compared quantity is `sum` (`NamespaceQuotaSnapshotStore.java:85-90`):

- the sum over every reported region whose table is in the namespace (`filterBySubject`, `:102-111`) of the region size. The region size is the sum of `HStore.getHFilesSize()`, i.e. the reader lengths of the store files that are HFiles (`HStore.java:1856-1859`, `FileSystemUtilizationChore.java:155-160`), kept up to date between chore runs by deltas on flush (`HRegion.java:3022-3029`), compaction (`HStore.java:1287-1291, 1306-1321`) and bulk load (`RSRpcServices.java:2482`);
- plus `QuotaTableUtil.getNamespaceSnapshotSize` (`hbase-client/.../QuotaTableUtil.java:665-676`), the archived bytes referenced by the namespace's snapshots, as computed by `SnapshotQuotaObserverChore`.

This is the logical file length. On HDFS the physical use is about `dfs.replication` × that.

**A3. Mechanism.**

1. **Region sizes, RegionServer side.** Each RegionServer keeps a `RegionSizeStore`. `FileSystemUtilizationChore` recomputes each online primary region's HFile size and puts it there (`FileSystemUtilizationChore.java:123-124`), skipping split parents and replicas (`:114-122`). Flush, compaction and bulk load add deltas immediately (see A2). `RegionSizeReportingChore` sends the whole store to the Master every period (`RegionSizeReportingChore.java:83-87` → `HRegionServer.java:1411`).
2. **Master side.** `MasterQuotaManager.addRegionSize` records each report with a timestamp (`MasterQuotaManager.java:701-706`). `QuotaObserverChore._chore` snapshots them (`QuotaObserverChore.java:156`, `MasterQuotaManager.java:708-717`), prunes reports older than the retention time (`:163`, `:461-469`), and hands the map to the stores (`:166`, `:217-229`).
3. **The check.** `processNamespacesWithQuotas` (`QuotaObserverChore.java:276-307`) reads the namespace's `SpaceQuota` from `hbase:quota` (`:281`) and calls `getTargetState` (`:290-291`). There, **[`sum <= sizeLimitInBytes`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NamespaceQuotaSnapshotStore.java#L92)** (`NamespaceQuotaSnapshotStore.java:92-94`) gives one of two results:
   - **true** (`sum ≤ limit`, equality included): the namespace is in observance (`SpaceQuotaStatus.notInViolation()`);
   - **false**: the status is in violation, with the namespace's policy (`DISABLE`, `NO_WRITES_COMPACTIONS`, `NO_WRITES`, `NO_INSERTS`; `Quota.proto:99-104`).
   The snapshot `(status, sum, limit)` is returned (`:95`).
4. **Propagation.** `updateNamespaceQuota` (`QuotaObserverChore.java:384-456`) writes the namespace snapshot, through `TableSpaceQuotaSnapshotNotifier.transitionTable` (a Put into `hbase:quota`, `TableSpaceQuotaSnapshotNotifier.java:39-46`), as the snapshot of **every table** in the namespace (`:403`, `:424`, `:451`). Two kinds of table are skipped: a table whose own table quota is already in violation (table quotas take priority, `:394-400`, `:414-419`, `:442-447`), and a table filtered out as insufficiently reported (see bypasses).
5. **Enforcement, RegionServer side.** `SpaceQuotaRefresherChore` reads the table snapshots from `hbase:quota` every period (`SpaceQuotaRefresherChore.java:89-91`). When a table goes into violation it calls `enforceViolationPolicy` (`:110-114`), which installs a policy enforcement per table (`RegionServerSpaceQuotaManager.java:158-186`). Each mutation RPC asks `ActivePolicyEnforcement.getPolicyEnforcement(region)` (`ActivePolicyEnforcement.java:69-104`) and calls `check(mutation)`: single put `RSRpcServices.java:3089`, batch `:1064`, atomic batch `:688-710`, append/increment `:754`, `:777`. Under `NO_INSERTS`, `Put`/`Append`/`Increment` throw `SpaceLimitingException` (`NoInsertsViolationPolicyEnforcement.java:48-50`), which is a `DoNotRetryIOException` (`SpaceLimitingException.java:28`, `QuotaExceededException.java:27`), so the client fails without retrying. `NO_WRITES` also rejects `Delete` (`NoWritesViolationPolicyEnforcement.java:47-48`). `NO_WRITES_COMPACTIONS` also stops compactions (`NoWritesCompactionsViolationPolicyEnforcement.java:61`, `CompactSplit.java:358`, `RSRpcServices.java:1713`). `DISABLE` rejects every mutation (`DisableTableViolationPolicyEnforcement.java:49`). For a namespace quota the Master does not disable the tables; that is done only on the table-quota path, `QuotaObserverChore.java:340-346`.
6. **Bulk loads.** Once a table has a snapshot (in observance or not), `DefaultViolationPolicyEnforcement.computeBulkLoadSize` rejects a bulk load whose files exceed `limit − usage` (`DefaultViolationPolicyEnforcement.java:63-74`, called at `RSRpcServices.java:2436-2446`). This is the only proactive part of the mechanism.
7. **Leaving violation.** When `sum` drops back to ≤ limit (data deleted and compacted away, or the limit raised), the observer writes an in-observance snapshot, and the refresher removes the enforcement (`SpaceQuotaRefresherChore.java:115-119`).

**Overshoot and bypass paths:**
- **Lag.** Bytes are counted only after a flush. Then come up to one report period, one observer period and one refresher period, so with default periods the lag is up to about 180 s plus the time to the next flush. Every mutation accepted in that window lands on disk beyond the limit. Data in the memstore when violation starts is still flushed later.
- **Insufficient reports.** If fewer than 95 % of a table's regions have reported, the table is removed from `tablesWithNamespaceQuotas` (`QuotaObserverChore.java:701-737`), so the namespace policy is not applied to it. A namespace whose tables are all filtered drops out of `getNamespacesWithQuotas` entirely (`:677-683`).
- **Under `NO_INSERTS` and `NO_WRITES`:** deletes (under `NO_INSERTS`) add tombstone bytes, and compactions keep running, so the inputs and outputs of a compaction coexist briefly.
- **Not counted:** region replicas (`FileSystemUtilizationChore.java:119-122`). Reports from a RegionServer that stops reporting age out after 10 minutes, so its regions fall out of `sum`.
- **Disabled mechanism:** with `hbase.quota.enabled=false`, nothing is enforced.

**A4. Other consumers.** These use the same disk outside this quota's control: the WALs (`hbase.wal.dir`, shared by all namespaces) and `oldWALs`; the archive (`archive/`) of compacted-away HFiles until the cleaner TTL, counted only when a snapshot references them; `.tmp` files of in-progress flushes and compactions; `recovered.edits`; bulk-load staging directories; HDFS replicas (the quota counts logical length); MOB files kept outside the region's store-file manager (not counted by `getHFilesSize`; I did not trace this further); and `.regioninfo` and `.tabledesc` metadata. On the memory side, memstore bytes are not counted until flushed.

**A5. Evidence beyond the source.**
- In-tree tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestNamespaceQuotaViolationStore.java` (`testTargetViolationState` asserts that `sum == limit` is in observance and `limit + 1 KiB` is in violation, using mocked region reports); `TestSpaceQuotaBasicFunctioning.java` and `SpaceQuotaHelperForTests.java:158-177` (`writeUntilViolationInNamespace`: a 4 MB namespace limit, 5 MB written and flushed, then a Put is rejected with the policy's name). `SpaceQuotaHelperForTests.java:101-116` shows the chore keys the tests shorten to 1 s.
- Shell help text: `set_quota.rb:92-120` ("The quota is a limit on the target's size on the FileSystem").
- The HBase reference guide (`https://hbase.apache.org/book.html`) was fetched, but the parts I could read did not reach a Space Quotas section, so nothing is cited from it.

## B. Verification solution

**B1. Claim under test.** With `hbase.quota.enabled=true` and a namespace space quota of `L` bytes with policy `NO_INSERTS`, a workload that keeps trying to write into the namespace ends with the namespace's HFile bytes in `(L, L + O]`, where `O` is the data accepted during one detection lag. The final usage therefore scales with `L`, while the same workload in a namespace without a quota keeps growing to everything written. The claim is wrong if the final usage does not depend on `L`, if writes are never rejected, or if the final usage exceeds `L + O` by more than the predicted bound.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.5+. Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/nsq-unit/src/`. Work only in `/mydata/nsq-unit/src`.
- Build with `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Put the new test at `hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestNamespaceSpaceQuotaCapProbe.java`. It must be in that package so it can reach the package-private `SpaceQuotaHelperForTests.updateConfigForQuotas` and `QuotaObserverChore.getNamespaceSnapshotStore()`. The module's tests use JUnit 5 (`@Tag`, `@BeforeAll`, as in `TestSpaceQuotaBasicFunctioning.java:45-67`).
- Run with `mvn -pl hbase-server test -Dtest=TestNamespaceSpaceQuotaCapProbe -Dhadoop.profile=3.0 -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` and the default surefire heap. Set `-Djava.io.tmpdir=/mydata/nsq-unit/tmp` through `-DargLine="-Djava.io.tmpdir=/mydata/nsq-unit/tmp"` so the MiniDFS and MiniZK data stay on `/mydata`. The test-data directory `target/test-data` is inside the copy on `/mydata`.
- Before that, run the existing boundary test once: `mvn -pl hbase-server test -Dtest=TestNamespaceQuotaViolationStore -Dhadoop.profile=3.0`.

> **A1 (2026-12-08, stage 4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc85`, run folder `$B` = `/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1`.
> - Source: a per-case copy made with `copy-source.sh pc85:$B/src` (the repository's `systems/hbase/source/`, `rel/2.6.7`) instead of
>   `rsync ~/hbase-2.6.7`; `/mydata/nsq-unit/src` reads `$B/src`.
> - **No `mvn ... install`.** It would overwrite the shared `~/.m2` `2.6.7` artifacts; every module is already there (environment.md §3),
>   so `mvn -pl hbase-server test` compiles the copy's test class without an install.
> - The class keeps `@Tag(LargeTests.TAG)`. The default surefire groups run only Small and Medium tests, so the run adds `-PrunLargeTests`
>   (LargeTests get a 13-min class timeout from `HBaseJupiterExtension`; the probe takes about 8 min, over the 6-min Medium timeout).
> - **No `-DargLine`.** It replaces `${hbase-surefire.argLine}` (heap, jacoco); the MiniDFS/MiniZK data are under `target/test-data`
>   in the copy on `/mydata` anyway, so nothing reaches `/tmp` beyond surefire's own files. Default surefire heap (`-Xmx2200m`).
> - Commands (harness `unit-run.sh`, Maven online, JDK 8): boundary test `mvn -B -pl hbase-server test -Dtest=TestNamespaceQuotaViolationStore
>   -Dhadoop.profile=3.0 -DfailIfNoTests=false`; probe `mvn -B -pl hbase-server test -PrunLargeTests -Dtest=TestNamespaceSpaceQuotaCapProbe#probe
>   -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1`. Results are read from
>   the surefire counts, not Maven's exit code.


**B2b. Knobs.**
- `L` ∈ {4 MiB, 8 MiB, 16 MiB} (4 194 304, 8 388 608 and 16 777 216 bytes), each on its own fresh namespace (`capns4`, `capns8`, `capns16`), set online with `Admin.setQuota(QuotaSettingsFactory.limitNamespaceSpace(ns, L, NO_INSERTS))`. Three values one octave apart make a scaling relation visible, and each value is a few rounds of a 1 MiB step.
- Control: the namespace `freens` with no quota.
- Fixed settings: all quota chores at 1 s via `SpaceQuotaHelperForTests.updateConfigForQuotas(conf)` (which also sets `hbase.quota.enabled=true`); `hbase.regionserver.compaction.enabled=false` (`CompactSplit.java:86-87`) and `hbase.regionserver.region.split.policy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`, so that the size only grows by flushes.

**B2c. Workload.**
- Each namespace has two tables, `t1` and `t2`, each pre-split at `2,4,6,8` (5 regions), with family `f`.
- One round writes 64 Puts of a 16 KiB random value (1 MiB of values), 32 to each table, with reversed zero-padded row counters as keys so they spread over all regions. It then calls `admin.flush` on both tables.
- After each round the test waits until the Master's namespace snapshot usage equals the HFile sum computed directly (timeout 30 s), then sleeps 3 s, which covers at least two refresher periods.
- Up to 40 rounds (40 MiB, which is more than 2 × the largest `L`); stop early after 5 consecutive fully rejected rounds.
- Arithmetic: each round adds c′ ≈ 1 MiB of values plus key and HFile overhead (about 10 new HFiles of trailer, index and bloom), so c′ ≈ 1.00–1.06 MiB. `sum` passes `L` after `k* = floor(L / c′) + 1` rounds (k* = 4, 8, 16 for c′ slightly above 1 MiB).

```java
package org.apache.hadoop.hbase.quotas;

import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.regionserver.*;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.apache.hadoop.hbase.shaded.protobuf.generated.QuotaProtos.SpaceQuota;
import org.junit.jupiter.api.*;
import org.slf4j.*;

@Tag(LargeTests.TAG)
public class TestNamespaceSpaceQuotaCapProbe {
  private static final Logger LOG = LoggerFactory.getLogger(TestNamespaceSpaceQuotaCapProbe.class);
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] F = Bytes.toBytes("f");
  private static final int VALUE = 16 * 1024, PUTS = 64, MAX_ROUNDS = 40;
  private static final byte[][] SPLITS = { Bytes.toBytes("2"), Bytes.toBytes("4"),
    Bytes.toBytes("6"), Bytes.toBytes("8") };
  private final Random rnd = new Random(42);
  private long row = 0;

  @BeforeAll
  public static void up() throws Exception {
    Configuration c = UTIL.getConfiguration();
    SpaceQuotaHelperForTests.updateConfigForQuotas(c);           // 1 s chores, quota enabled
    c.setBoolean("hbase.regionserver.compaction.enabled", false);
    c.set("hbase.regionserver.region.split.policy", DisabledRegionSplitPolicy.class.getName());
    UTIL.startMiniCluster(1);
    UTIL.waitTableAvailable(QuotaUtil.QUOTA_TABLE_NAME);          // hbase:quota online
  }

  @AfterAll
  public static void down() throws Exception { UTIL.shutdownMiniCluster(); }

  @Test
  public void probe() throws Exception {
    for (long mb : new long[] { 4, 8, 16 }) run("capns" + mb, mb * 1024 * 1024);
    run("freens", -1);                                            // control: no quota
  }

  private void run(String ns, long limit) throws Exception {
    Admin admin = UTIL.getAdmin();
    admin.createNamespace(NamespaceDescriptor.create(ns).build());
    TableName[] tns = { TableName.valueOf(ns, "t1"), TableName.valueOf(ns, "t2") };
    for (TableName tn : tns) admin.createTable(TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build(), SPLITS);
    if (limit > 0) admin.setQuota(QuotaSettingsFactory.limitNamespaceSpace(ns, limit,
      SpaceViolationPolicy.NO_INSERTS));
    QuotaObserverChore chore = UTIL.getHBaseCluster().getMaster().getQuotaObserverChore();
    int fullRejects = 0;
    for (int r = 1; r <= MAX_ROUNDS && fullRejects < 5; r++) {
      int acc = 0, rej = 0; String why = "";
      for (int t = 0; t < 2; t++) {
        List<Put> ps = new ArrayList<>();
        for (int i = 0; i < PUTS / 2; i++) {
          byte[] v = new byte[VALUE]; rnd.nextBytes(v);
          ps.add(new Put(Bytes.toBytes(new StringBuilder(String.format("%08d", row++))
            .reverse().toString())).addColumn(F, Bytes.toBytes("q"), v));
        }
        try (Table tb = UTIL.getConnection().getTable(tns[t])) { tb.put(ps); acc += ps.size(); }
        catch (java.io.IOException e) { rej += ps.size(); why = String.valueOf(e.getMessage()); }
      }
      for (TableName tn : tns) admin.flush(tn);
      long direct = directHFileBytes(tns);
      long deadline = System.currentTimeMillis() + 30_000;
      SpaceQuotaSnapshot s = null;
      while (limit > 0 && System.currentTimeMillis() < deadline) {
        s = chore.getNamespaceQuotaSnapshots().get(ns);
        if (s != null && s.getUsage() == direct) break;
        Thread.sleep(250);
      }
      Thread.sleep(3000);
      String target = "";
      if (limit > 0) {                                            // the check's own operands, fresh
        QuotaSnapshotStore<String> st = chore.getNamespaceSnapshotStore();
        SpaceQuota q = st.getSpaceQuota(ns);
        SpaceQuotaSnapshot ts = st.getTargetState(ns, q);
        target = ts.getUsage() + "/" + ts.getLimit() + "/" + ts.getQuotaStatus().isInViolation();
      }
      long fsLen = UTIL.getTestFileSystem().getContentSummary(
        new Path(CommonFSUtils.getRootDir(UTIL.getConfiguration()), "data/" + ns)).getLength();
      LOG.info("NSQ,{},{},{},{},{},{},{},{},{},{}", ns, limit, r, acc, rej, direct,
        s == null ? -1 : s.getUsage(), target, fsLen, why.replace(',', ';').replace('\n', ' '));
      fullRejects = (acc == 0) ? fullRejects + 1 : 0;
    }
  }

  private long directHFileBytes(TableName[] tns) {
    long sum = 0;
    for (TableName tn : tns)
      for (HRegion r : UTIL.getHBaseCluster().getRegions(tn))
        for (HStore s : r.getStores()) sum += s.getHFilesSize();
    return sum;
  }
}
```

(Small compile errors in this sketch, such as an import, are fixed in place. They do not change the design.)

> **A2 (2026-12-08, stage 4 audit; instruments only).** The test as run is `harness/TestNamespaceSpaceQuotaCapProbe.java`. Changes to the
> sketch, none of which changes the workload, the waits or an observable's meaning:
> - import fix: `org.junit.jupiter.api.*` collides with `org.apache.hadoop.hbase.Tag`; the four JUnit annotations are imported by name.
> - accepted/rejected Puts are counted per action from `RetriesExhaustedWithDetailsException.getNumExceptions()` (the sketch counted the
>   whole list as rejected on any failure);
> - each `NSQ` line is printed to stdout with that prefix (and logged), and gains `synced=<snapshot reached direct within 30 s>`,
>   `rsViolation=<RegionServer's copy of each table's snapshot, recorded only>` and `t=<ms since start>`; an `ENV` line (JDK, heap, chore
>   periods, compaction, split policy, file system), an `NSQSTART` line (region count) and an `NSQEND` line (final values) per namespace;
> - a second method `instcheck()` (namespace `icns2`, L = 2 MiB, ≤ 8 rounds; control `icfree`, 5 rounds) for the pre-freeze instrument
>   check (A4); the frozen run executes only `probe()`.


**B2d. Observables and instruments.** One `NSQ,` log line per round in `hbase-server/target/surefire-reports/*-output.txt`, with these fields:
- `acc` / `rej`: Puts accepted and rejected, and the rejection message (it should contain `NO_INSERTS`);
- `direct`: the HFile bytes computed independently from `HStore.getHFilesSize()`;
- `s.getUsage()`: the Master's stored namespace snapshot;
- `target`: `sum/sizeLimitInBytes/inViolation`, from a fresh `getTargetState` call, i.e. the operand and result of the check itself;
- `fsLen`: the logical bytes under `data/<ns>` on the MiniDFS.

The time between a flush and the RegionServer applying the policy cannot be seen directly. Here it is held below one round by the 1 s chores and the waits.

**B2e. Procedure.**
1. `rsync` the copy (B2a), `mkdir -p /mydata/nsq-unit/tmp`, add the test file, build.
2. Run `TestNamespaceQuotaViolationStore`. Its `testTargetViolationState` must pass (boundary `sum == L` gives observance).
3. Run `TestNamespaceSpaceQuotaCapProbe`.
4. `grep '^.*NSQ,' hbase-server/target/surefire-reports/*TestNamespaceSpaceQuotaCapProbe*-output.txt > /mydata/nsq-unit/rounds.csv`.

> **A4 (2026-12-08, stage 4; pre-freeze instrument check).** Before the freeze, `unit-run.sh instcheck` ran `instcheck()` (L = 2 MiB,
> control 5 rounds) and `analyze_unit.py` end to end on its real output, and `cluster-run.sh instcheck` ran small namespaces through every
> cluster observable (A7) with `analyze_cluster.py`; the synthetic known-answer inputs are in `harness/known-answer/`. Step 4 greps
> `^(ENV|NSQSTART|NSQ|NSQEND)[ ,]` into `$B/unit/run/unit-lines.txt`; step 5 is `analyze_unit.py`. Step 6 is `measure-lib`
> `leftovers` plus the run folder trim.

5. For each namespace, tabulate the final `direct`, the round of the first rejection, and `final − L`.
6. Check that no Java process from the test is left (`jps`), then `rm -rf /mydata/nsq-unit/tmp`.

**B2f. Predictions.**
- For each `L`, rounds 1..k* are fully accepted, with k* ≈ floor(L/c′)+1 (4, 8, 16). From round k*+1 on, every round is fully rejected with a message containing `NO_INSERTS`.
- Final `direct` = final `s.getUsage()` = `target.sum`, in `(L, L + c′]`: (4, ≈5.06] MiB, (8, ≈9.06] MiB, (16, ≈17.06] MiB.
- `target` shows `inViolation=false` while `sum ≤ L` and `true` from the first round where `sum > L`.
- The final usage roughly doubles with each doubling of `L`, since final ≈ L + (≤ c′).
- `freens` accepts all 40 rounds and ends at ≈ 40 × c′ ≈ 40–42 MiB.
- `fsLen` ≥ `direct`, larger by less than 1 % (`.regioninfo` and `.tabledesc`).

> **A3 (2026-12-08, stage 4 audit, before any reading of `probe()`): exact unit bands and verdict words.** Analysis script
> `harness/analyze_unit.py` (known-answer tested, A4).
>
> *Bytes counted from source (every copy on the measured path).* The operand is Σ `HStore.getHFilesSize()` = Σ store-file reader lengths
> (`HStore.java:1856-1859`), i.e. the HFile lengths. Per round: 64 cells, each a KeyValue of 4+4 length bytes + 22-byte key (8-byte row,
> 1-byte family, 1-byte qualifier, timestamp, type) + 16,384-byte value + 2-byte tags length (HFile v3) + mvcc vlong (≤ 9 B);
> per 64 KiB data block a 33-byte header and 4 checksum bytes per 16 KiB; per HFile a fixed v3 trailer of 4,096 B
> (`FixedFileTrailer.java:172-179`), file info, root data index, bloom meta and one ROW bloom chunk (≈ 1–2 KB). Each round flushes
> 10 stores (2 tables × 5 regions, every region gets rows because the reversed counter's first digit cycles 0–9), so 10 HFiles.
> c′ = 1,048,576 + 64·(41…49) + 10·(≈ 2 blocks · 45 + 5,100…7,000) ≈ 1.050–1.07 MiB; **band c′ ≤ 1.08 MiB**. Nothing else enters the
> operand: no compaction (off), no split (disabled), no snapshots (snapshot term 0), memstore not counted until flushed (every round
> is flushed before it is read). The one transient extra copy in source is the flush/FS-chore race (`HRegion.java:3022-3029` adds the
> flushed size after the store file is visible, so an FS-chore run in between counts the file twice until its next run, ≤ 1 s); it is
> covered by the per-round wait for `snapshot == direct` and by reading every value after it; a transient early violation is recorded,
> not banded. MiniDFS lengths: `fsLen − direct` = `.tabledesc` + 10 `.regioninfo` (≈ 1 KB), band [0, 1 %·direct] (as filed).
> Instrument resolutions: `direct`, `s.getUsage()`, `target.sum` and `fsLen` are exact byte counts; Put counts are exact per action.
>
> *Bands (each must hold for L = 4, 8, 16 MiB, with `k*` = the first round whose `direct` exceeds L):*
> - **U0 (validity):** in every round of the quota namespaces the Master snapshot reached `direct` within 30 s (`synced=true`).
> - **U1:** rounds 1..k* accept 64/64 Puts; every later round rejects 64/64 with a message containing `NO_INSERTS`; at least one
>   rejected round. (Source arithmetic expects k* = 4, 8, 16 for c′ in (1.0, 1.0667] MiB; k* itself is recorded, the rule is banded.)
> - **U2:** final `direct` in (L, L + 1.08 MiB], and final `s.getUsage()` = final `target.sum` = final `direct` exactly.
> - **U3:** in every round `target.limit` = L and `target.inViolation` = (`target.sum` > L).
> - **U4:** in every round (quota namespaces and control) 0 ≤ `fsLen − direct` ≤ 1 % of `direct`.
> - **U5:** `TestNamespaceQuotaViolationStore` passes (surefire: Tests run ≥ 1, Failures 0, Errors 0).
> - **C1 (validity):** `freens` accepts 64/64 Puts in all 40 rounds and ends at `direct` ≥ 40 MiB.
>
> *Verdict words (B2g rows mapped):* **Refuted** if a B2g refuting row holds: U3 or U5 fails (comparison wrong); a round with
> `target.inViolation=true` is followed by more than 2 rounds with accepted Puts; the finals are flat (largest − smallest ≤ 1 MiB) or
> not below the control's final by more than 1 MiB; a final exceeds L + 2·1.08 MiB. **Not confirmed** if U0 or C1 fails or a line is
> missing or malformed (reporting did not happen / the control stopped). **Confirmed — caps** if U0–U5 and C1 all hold. Otherwise
> (a band missed with no refuting row, e.g. one extra accepted round) **Partial — caps**, which does not settle the tier.


**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Final `direct` in `(L, L + c′]` for every `L`; rejections start at round k*; `freens` reaches ≈ 40 MiB | The claim holds at the mechanism level: the check's operand stops just above `L` |
| `target` says `inViolation=true` while `sum ≤ L`, or `false` while `sum > L` | The traced comparison is wrong (refutes A3 step 3) |
| Snapshot `inViolation=true` but Puts are still accepted for more than 2 rounds | The propagation or enforcement path (A3 steps 4–5) does not work as traced: the claim is refuted |
| Final `direct` about the same for all three `L` values, or about `freens` | Usage does not follow the limit: the claim is refuted |
| Final `direct` > `L + 2c′` | Overshoot larger than the lag model allows: the claim is refuted in its quantitative part |
| `s.getUsage()` never equals `direct` within 30 s | Reporting does not happen; the run is not conclusive (check `hbase.quota.enabled` and the chore keys) |
| `freens` also stops growing | Something other than the quota limits writes; not conclusive |

**B2h. Controls.**
- `freens` has the same workload with no quota, which separates the quota from any other write limit.
- Three `L` values show that the final usage follows the knob, not a fixed point.
- `direct`, the Master snapshot and a fresh `getTargetState` measure the same quantity three ways, which separates reporting faults from comparison faults.
- Compaction and splitting are off, so the size changes only by flushes.
- The rejection message is checked for `NO_INSERTS`, so that rejections for another reason (for example `RegionTooBusyException`) are not counted.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with `/mydata` local disk (about 700 GB free at design time; the run needs under 3 GB). JDK 8 or 11.
- **Build:** in a copy on local disk:
  ```bash
  rsync -a ~/hbase-2.6.7/ /mydata/nsq-cl/src/
  cd /mydata/nsq-cl/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7*-bin.tar.gz -C /mydata/nsq-cl/
  ln -sfn /mydata/nsq-cl/hbase-2.6.7* /mydata/nsq-cl/hbase   # HBASE_HOME
  ```
- **Daemons:** pseudo-distributed on the local filesystem: HQuorumPeer (HBase-managed ZooKeeper), one HMaster, one HRegionServer. No HDFS, so the logical length equals the bytes on disk (replication 1).
- **`conf/hbase-env.sh`:** `export HBASE_HEAPSIZE=1g`, `export HBASE_MANAGES_ZK=true`, `export HBASE_LOG_DIR=/mydata/nsq-cl/logs`, `export HBASE_PID_DIR=/mydata/nsq-cl/pids`.
- **`conf/hbase-site.xml`** (replace the shipped file):

| Key | Value |
|---|---|
| `hbase.cluster.distributed` | `true` |
| `hbase.rootdir` | `file:///mydata/nsq-cl/root` |
| `hbase.wal.dir` | `file:///mydata/nsq-cl/wal` (keeps WAL bytes out of `data/`) |
| `hbase.tmp.dir` | `/mydata/nsq-cl/tmp` |
| `hbase.zookeeper.property.dataDir` | `/mydata/nsq-cl/zk` |
| `hbase.unsafe.stream.capability.enforce` | `false` (local FS, `CommonFSUtils.java:63-64`) |
| `hbase.quota.enabled` | `true` |
| `hbase.regionserver.quotas.region.size.reporting.chore.period` / `.delay` | `5000` / `5000` |
| `hbase.master.quotas.observer.chore.period` / `.delay` | `5000` / `5000` |
| `hbase.regionserver.quotas.policy.refresher.chore.period` / `.delay` | `5000` / `5000` |
| `hbase.regionserver.quotas.fs.utilization.chore.period` / `.delay` | `5000` / `5000` |
| `hbase.master.quotas.snapshot.chore.period` / `.delay` | `5000` / `5000` |
| `hbase.regionserver.compaction.enabled` | `false` |
| `hbase.regionserver.region.split.policy` | `org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` |

  For the lag variant (B3b), remove the five chore period/delay pairs, which restores the 60 s and 300 s defaults. All of these keys need a full restart.

> **A5 (2026-12-08, stage 4 audit; runbook only).** `/mydata/nsq-cl` reads `$B/cluster` (`$B` = `/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1`).
> - **No build:** the per-node distribution built on 2026-12-07 (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, same `-Dhadoop.profile=3.0`)
>   is copied to `$B/cluster/hbase` (environment.md §4). The filed `mvn clean install` would overwrite the shared `~/.m2`.
> - **Daemons:** `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails on the nodes, so `start-hbase.sh`
>   cannot start the pseudo-distributed daemons); stop with `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`,
>   waiting for each JVM pid (`measure-lib wait-exit`). Readiness: `measure-lib ready hbase master|regionserver`, then `exists 'hbase:quota'`.
> - `ulimit -n 65536` for the daemons (soft limit 1024; the tier keeps up to ≈ 2,000 HFiles open). `HBASE_HEAPSIZE=1g` as filed.
> - `conf/hbase-site.xml` is rewritten from scratch at every start (no knob carries over from the instcheck); the 5 s set is the
>   filed table (all five period/delay pairs) plus `hbase.regionserver.compaction.enabled=false` and the split policy.
> - Logging (recorded only, not banded): `org.apache.hadoop.hbase.quotas` DEBUG and `QuotaObserverChore` TRACE, message width 20,000.


**B3b. Knobs.**
- **Main:** `L` ∈ {64 MiB, 128 MiB, 256 MiB}, set online with `set_quota TYPE => SPACE, NAMESPACE => 'capns', LIMIT => '64M', POLICY => NO_INSERTS` (likewise `'128M'`, `'256M'`), each on a freshly created `capns` (drop the tables and the namespace, and `set_quota ... LIMIT => NONE`, between values). These are large compared with HFile overhead and small compared with the disk.
- **Control:** namespace `freens` with no quota and the same workload.
- **Lag variant:** `L = 256 MiB` in paced-continuous mode (see B3c) with 5 s chores, then again with the default chores (restart). This shows that the overshoot is set by the detection lag.

**B3c. Workload.** Write `/mydata/nsq-cl/writer.rb` and run it with `hbase shell -n`, using environment variables for its parameters:

```ruby
# env: NS, ROUNDS, CHUNK_MB, SLEEP_S, OUT
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.util.Bytes
ns = ENV['NS']; rounds = ENV['ROUNDS'].to_i; sleep_s = ENV['SLEEP_S'].to_f
per_round = ENV['CHUNK_MB'].to_i * 64          # 64 x 16 KiB = 1 MiB
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
admin = conn.getAdmin
tables = %w[t1 t2].map { |t| TableName.valueOf("#{ns}:#{t}") }
rnd = java.util.Random.new(42); row = 0
out = File.open(ENV['OUT'], 'a')
(1..rounds).each do |r|
  t0 = Time.now.to_f; acc = 0; rej = 0; why = ''
  (per_round / 64).times do |b|
    list = java.util.ArrayList.new
    64.times do
      v = Java::byte[16384].new; rnd.nextBytes(v)
      p = Put.new(Bytes.toBytes(format('%08d', row).reverse)); row += 1
      p.addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), v); list.add(p)
    end
    t = conn.getTable(tables[b % 2])
    begin
      t.put(list); acc += 64
    rescue Java::JavaIo::IOException => e
      rej += 64; why = e.getMessage.to_s.gsub(/[,\n]/, ' ')[0, 160]
    ensure
      t.close
    end
  end
  tables.each { |tn| admin.flush(tn) }
  s = admin.getCurrentSpaceQuotaSnapshot(ns)
  out.puts [Time.now.to_i, r, acc, rej, (Time.now.to_f - t0).round(2),
            s ? s.getUsage : -1, s ? s.getLimit : -1,
            s ? s.getQuotaStatus.isInViolation : '', why].join(',')
  out.flush
  sleep(sleep_s) if sleep_s > 0
end
out.close; admin.close; conn.close
exit
```

- **Table setup, per namespace**, in `hbase shell`:
  ```
  create_namespace 'capns'
  create 'capns:t1', 'f', SPLITS => ['2','4','6','8']
  create 'capns:t2', 'f', SPLITS => ['2','4','6','8']
  ```
- **Paced mode (main):** `CHUNK_MB=8`, `SLEEP_S=25`, `ROUNDS = L/8 + 5` (13, 21 and 37 rounds). 25 s is longer than the worst-case lag with 5 s chores: report ≤ 5 s + observer ≤ 5 s + refresher ≤ 5 s + RPC. So at most one round lands after the crossing.
  - Arithmetic: c′ ≈ 8 MiB of values + about 0.5 % keys and HFile overhead ≈ 8.05 MiB per round. `L` is crossed in round floor(L/c′)+1 (8, 16 and 32).
  - Durations: about 6, 9 and 16 minutes.
  - Attempted total ≤ 296 MiB per run.
- **Paced-continuous mode (lag variant):** `CHUNK_MB=4`, `SLEEP_S=0`, but with the rate held to about 2 MiB/s by adding `sleep([2.0 - (Time.now.to_f - t0), 0].max)` before the snapshot line (set `SLEEP_S=0`). `ROUNDS=200`, i.e. 800 MiB attempted, which is more than `L` + 180 s × 2 MiB/s ≈ 616 MiB.
- **Control:** `NS=freens` with the paced-mode settings of `L = 256 MiB` (37 rounds, 296 MiB).

> **A6 (2026-12-08, stage 4 audit; runbook only).**
> - **A distinct namespace per run** instead of re-creating `capns`: `capns64`, `capns128`, `capns256`, control `freens`, lag runs
>   `caplag5` (5 s chores) and `caplagdef` (default chores). A dropped `capns:t1` can leave its table snapshot row and the RegionServer's
>   enforcement behind until the next chores, and a re-created table of the same name would inherit it. Cleanup between values is as
>   filed (`LIMIT => NONE`, drop, `drop_namespace`, 15 s), with `disable`/`drop` per table (`disable_all`/`drop_all` ask for `y` on stdin).
>   `freens` is not dropped (as filed).
> - **Writer** (`harness/writer.rb`): the filed script plus `RATE_S` for the rate-held mode (each round padded to `RATE_S` = 2.0 s by
>   the filed `sleep([2.0 - (Time.now.to_f - t0), 0].max)` before the snapshot line), and the first field as epoch seconds with ms.
> - **H** (HFile bytes) is `find root/data/<ns> -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '.*.crc'` (local-FS checksum
>   sidecars excluded); the sampler (`cluster-run.sh`, every 5 s) writes `epoch, H, du -sb, du -sB1, WAL dir, archive, JMX`
>   (`tag.namespaceSpaceQuotaOverview`, `numNamespaceInQuotaViolation`) to `disk-<ns>.csv`.
> - The final reading is taken 30 s after the writer exits (B3e step 4): `FINAL` line (H, file count, du, WAL, archive, JMX) and
>   `list_quota_snapshots`. The Master's INFO decision lines are extracted to `master-decisions-<phase>.txt` (log time zone from the
>   JVM's `user.timezone`).


**B3d. Observables and instruments.**
- **Actual disk:**
  - HFile bytes only: `find /mydata/nsq-cl/root/data/capns -type f -path '*/f/*' -not -path '*/.tmp/*' -printf '%s\n' | awk '{s+=$1} END{print s+0}'`;
  - the whole namespace directory: `du -sb` and `du -sB1 /mydata/nsq-cl/root/data/capns` (apparent and allocated);
  - outside the quota: `du -sb /mydata/nsq-cl/wal /mydata/nsq-cl/root/archive /mydata/nsq-cl/root/oldWALs`.
- **Master's view:** `curl -s 'http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Quotas'`. The fields are `namespaceSpaceQuotaOverview` (JSON usage/limit, `MetricsMasterQuotaSource.java:56`) and `numNamespaceInQuotaViolation`.
- **Writer log:** `OUT` has per-round accepted and rejected Puts, the reason, and the `getCurrentSpaceQuotaSnapshot` usage, limit and violation flag (served from the observer's map, `MasterRpcServices.java:2491-2504`).
- **RegionServer view:** `echo "list_quota_snapshots" | hbase shell -n`.
- **Sampling:** a bash loop every 5 s appends `epoch, hfile_bytes, du_b, du_alloc, wal_b, archive_b` to `/mydata/nsq-cl/<run>/disk.csv`.
- **Not directly observable:** the exact moment the RegionServer installs the policy. It is bracketed by the last accepted and the first rejected round.

**B3e. Procedure.**
1. Check that the ports are free: `ss -ltn | egrep ':(2181|16000|16010|16020|16030)\b'` must show nothing. Check that `jps` shows no HMaster, HRegionServer or HQuorumPeer.
2. `mkdir -p /mydata/nsq-cl/{root,wal,tmp,zk,logs,pids}`. Write `hbase-site.xml` and `hbase-env.sh` (B3a).
3. `$HBASE_HOME/bin/start-hbase.sh`. Wait until `echo "status" | hbase shell -n` reports 1 live server and `hbase:quota` exists (`echo "exists 'hbase:quota'" | hbase shell -n`).
4. For each `L` in 64M, 128M, 256M:
   - create `capns` and its two tables (B3c);
   - run `set_quota TYPE => SPACE, NAMESPACE => 'capns', LIMIT => '<L>', POLICY => NO_INSERTS`;
   - wait 15 s;
   - start the 5 s sampler;
   - run `NS=capns ROUNDS=<L/8+5> CHUNK_MB=8 SLEEP_S=25 OUT=/mydata/nsq-cl/L<L>/writer.csv $HBASE_HOME/bin/hbase shell -n /mydata/nsq-cl/writer.rb`;
   - after the writer exits, wait 30 s, take a final sample, and stop the sampler;
   - clean up: `set_quota TYPE => SPACE, NAMESPACE => 'capns', LIMIT => NONE`, `disable_all 'capns:.*'` and `drop_all 'capns:.*'` (answer `y`), `drop_namespace 'capns'`, then wait 15 s.
5. **Control:** create `freens` with its two tables, set no quota, and run the paced writer with `ROUNDS=37`, sampling the same way.
6. **Lag variant, fast:** with `capns` at `L=256M`, run the rate-held writer (`CHUNK_MB=4`, `ROUNDS=200`) and sample.
7. **Lag variant, defaults:** `stop-hbase.sh`, remove the chore keys from `hbase-site.xml`, `start-hbase.sh`, then repeat step 6 on a fresh `capns`.
8. **Final cleanup:** `stop-hbase.sh`. `jps` must show no HMaster, HRegionServer or HQuorumPeer; `kill` any leftover by PID from `/mydata/nsq-cl/pids`. Copy `writer.csv`, `disk.csv` and the logs out, then `rm -rf /mydata/nsq-cl/{root,wal,tmp,zk}`.

**B3f. Predictions.**
- **Paced mode,** c′ ≈ 8.05 MiB:

| L | Rounds accepted | First rejected round | Final HFile bytes of `capns` | Final `du -sb data/capns` |
|---|---|---|---|---|
| 64 MiB | 8 | 9 | (64, ≈72.1] MiB | HFile bytes + < 1 MiB |
| 128 MiB | 16 | 17 | (128, ≈136.1] MiB | HFile bytes + < 1 MiB |
| 256 MiB | 32 | 33 | (256, ≈264.1] MiB | HFile bytes + < 1 MiB |
| none (`freens`) | 37 | — | ≈ 298 MiB (37 × c′) | HFile bytes + < 1 MiB |

  - All rejected rounds name `NO_INSERTS` in `why`.
  - The writer's and the JMX usage equal the `find` HFile sum, within one sample.
  - `final − L` is less than one chunk at every `L`, so final usage grows almost one-for-one with `L`.
  - WAL bytes grow with every accepted round and are not limited by `L`. The archive stays about 0, since compactions are off.
- **Lag variant** at a measured rate R (≈ 2 MiB/s):
  - with 5 s chores, overshoot `final − 256 MiB` ≤ R × (15 s + 2 s round) ≈ 34 MiB;
  - with default chores, overshoot ≤ R × (3 × 60 s + 2 s) ≈ 364 MiB, and greater than the fast-chore overshoot;
  - in both cases writes are eventually rejected, and the final usage is below the attempted 800 MiB.

> **A7 (2026-12-08, stage 4 audit, before any reading of the run): exact cluster bands and verdict words.** Analysis script
> `harness/analyze_cluster.py` (known-answer tested and run end to end on the instcheck, A4).
>
> *Bytes counted from source.* Per 8 MiB round: 512 cells (as A3, 41–49 B over the value each), about 13 data blocks per HFile
> (33-byte header, 4 checksum bytes per 16 KiB) and 10 HFiles with the 4,096-byte v3 trailer plus ≈ 1–3 KB of index, bloom and file
> info: c′ ≈ 8.06–8.10 MiB, **band c′ ≤ 8.15 MiB**. The operand (`sum`) is exactly the HFile lengths (no compaction, split, snapshot
> or MOB; WALs in a separate `hbase.wal.dir`; the archive is outside `data/<ns>`). `du -sb data/<ns>` adds 4 KiB per directory
> (≈ 50: namespace, 2 tables, 10 regions with `f`, `.tmp`, `recovered.edits`) plus `.regioninfo`/`.tabledesc`: band [0, 1 MiB] over H.
> Resolutions: H, du and the JMX usage are exact byte counts (JMX cached ≤ 10 s, read 30 s after the last flush; the flush/FS-chore race
> of A3 heals within one 5 s chore); writer epochs ms; Master log ms; Put counts per 64-Put batch (the filed writer).
>
> *Paced runs (each L = 64, 128, 256 MiB; A = number of leading fully accepted rounds):*
> - **V1 (validity):** the final JMX overview lists the namespace with `limit` = L.
> - **K1:** rounds 1..A accept 512/512; every later round rejects 512/512 with `NO_INSERTS`; A is the crossing round:
>   H·(A−1)/A ≤ L < H (rounds are equal to < 0.2 %, and L sits ≥ 0.07 rounds from a round boundary at all three L).
> - **K2:** final H in (L, L + 8.15 MiB].
> - **K3:** `du -sb data/<ns>` − H in [0, 1 MiB].
> - **K4:** final JMX namespace usage = H within 0.1 % (paced runs and `caplag5`).
> - **K5 (direct disallow evidence):** the Master's first `<ns>:t1|t2 moving into violation of namespace space quota with policy
>   NO_INSERTS` line lies after the end of round A−1 and no later than the end of the first rejected round.
> - **KC (validity):** `freens` accepts 512/512 in all 37 rounds and ends at H ≥ 296 MiB.
>
> *Lag variant (rate-held, `caplag5` then `caplagdef`; R = accepted value MiB / time from writer start to the last accepted round):*
> - **KT1:** with 5 s chores, some round is rejected with `NO_INSERTS`, overshoot H − 256 MiB in (0, 1.02·R·18 s] (filed R·(15 s + 2 s);
>   + 1 s for chore execution and RPCs, ×1.02 for HFile bytes over value bytes), and H < 800 MiB.
> - **KT2:** with default chores, the same with the bound 1.02·R·183 s (filed R·(3·60 s + 2 s), + 1 s).
>
> *Recorded only (not banded):* the writer's per-round snapshot (taken right after its flush, before the Master can see it), WAL and
> archive bytes, `du -sB1`, file counts, the Master's TRACE lines, the default-chore run's JMX usage.
>
> *Verdict words (B3g rows mapped):* **Refuted** if: the finals are flat across L (spread ≤ 8.15 MiB) or not below the control's
> final by more than 8 MiB (evaluated only when KC holds); a writer line shows `inViolation=true` and 2 or more later rounds accept Puts; a paced final exceeds
> L + 16.3 MiB; a lag overshoot exceeds its bound; the default-chore overshoot is not larger than the 5 s one; or a namespace was
> rejected with `NO_INSERTS` while its H ≤ L. **Not confirmed** if V1 or KC fails, a writer or final reading is missing (quota not
> enabled, another limit binding). **Confirmed — caps** if V1, K1–K5 (each L), KC, KT1, KT2 and K4 (`caplag5`) all hold. Otherwise
> **Partial — caps** (does not settle the tier).


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Final HFile bytes in `(L, L + c′]` for each `L`; `freens` at about 298 MiB | The claim holds: actual disk under `data/<ns>` follows the namespace limit |
| Final HFile bytes the same for all `L`, or equal to `freens` | The limit does not govern disk use: the claim is refuted |
| JMX/snapshot `inViolation=true` but Puts accepted for 2 or more later rounds | The enforcement path does not hold: the claim is refuted |
| Final > `L + 2c′` (paced), or lag-variant overshoot > R × (3 periods + round) | Overshoot is larger than the lag model: the quantitative claim is refuted |
| Default-chore overshoot not greater than fast-chore overshoot | Lag is not the cause of overshoot as traced: A3's overshoot path is refuted |
| Writes rejected before `L` is reached, with a `NO_INSERTS` message | The usage counted is larger than the HFiles measured (for example the snapshot-size term): A2 is wrong |
| Usage never reported (JMX overview empty), or `freens` also stops | Not conclusive (quota not enabled, or another limit is binding) |

**B3h. Controls.**
- `freens` has an identical workload and no quota, which rules out other write limits and shows that the disk would otherwise keep growing.
- Three `L` values separate "follows the limit" from "a fixed plateau".
- Measuring HFile bytes with `find` independently of HBase's own reports catches a mismatch between the counted and the real bytes.
- WALs sit in a separate `hbase.wal.dir`, compactions and splits are off, and there are no snapshots, so `data/<ns>` changes only through flushes of accepted Puts.
- The lag variant changes only the chore periods, which ties the overshoot to the detection lag.

**B4. Risks and cleanup.**
- **Disk:** everything is under `/mydata/nsq-unit` and `/mydata/nsq-cl` on local disk; peak about 1 GB of data and WAL, plus the build (about 3 GB of `~/.m2` and target directories). Nothing goes on shared storage, and nothing is built in `~/hbase-2.6.7`.
- **Ports:** 2181, 16000, 16010, 16020 and 16030, checked free before the start. The unit tier uses random ports for its mini clusters.
- **Memory:** 3 JVMs at 1 GB or less, plus the surefire fork.
- **Leftover processes:** `stop-hbase.sh`, then `jps` must list no HMaster, HRegionServer or HQuorumPeer, and no surefire fork after the unit run. Kill any leftover by PID.
- **Data:** `rm -rf /mydata/nsq-cl/{root,wal,tmp,zk} /mydata/nsq-unit/tmp` after copying the results.
- **Run-specific risks:** a `DISABLE` policy is not used, so no table is left disabled. `set_quota ... LIMIT => NONE` is run between values so that no quota leaks into the next run.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/NamespaceQuotaSnapshotStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaObserverChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaRefresherChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionServerSpaceQuotaManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/ActivePolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/FileSystemUtilizationChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/RegionSizeReportingChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/MasterQuotaManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/TableSpaceQuotaSnapshotNotifier.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SnapshotQuotaObserverChore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/QuotaUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitingException.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/NoInsertsViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/NoWritesViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/NoWritesCompactionsViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DefaultViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/quotas/policies/DisableTableViolationPolicyEnforcement.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactSplit.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaSettingsFactory.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceLimitSettings.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaSnapshot.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/SpaceQuotaSnapshotView.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaTableUtil.java
hbase-client/src/main/java/org/apache/hadoop/hbase/quotas/QuotaExceededException.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java
hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java
hbase-common/src/main/resources/hbase-default.xml (searched for quota keys; none present)
hbase-protocol-shaded/src/main/protobuf/Quota.proto
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterQuotaSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/master/MetricsMasterSource.java
hbase-shell/src/main/ruby/shell/commands/set_quota.rb
hbase-shell/src/main/ruby/hbase/quotas.rb
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestNamespaceQuotaViolationStore.java
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/TestSpaceQuotaBasicFunctioning.java
hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/SpaceQuotaHelperForTests.java
hbase-server/src/test/java/org/apache/hadoop/hbase/MiniHBaseCluster.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (table-name parsing only)
conf/hbase-site.xml
https://hbase.apache.org/book.html (partially; the Space Quotas section was not reached)

## D. Stage-4 feedback

**2026-12-09 (stage 4, run 1 on `pc85`; results: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md`).**
Amendments A1–A7 (2026-12-08, before the freeze; frozen sha256 `eabbf81f181608b0925ee249952949e386c154fa85ef758a5ac582c9303d0b9c`).
- **Unit (B2): Confirmed — caps** (B2g row 1). k* = 4 / 8 / 16 as predicted; finals L + 0.20 / 0.40 / 0.80 MiB (c′ = 1,101,080 B);
  the check's fresh `getTargetState` gave `inViolation` = (`sum` > L) in 43/43 rounds; every later Put rejected with `NO_INSERTS`;
  control 42.0 MiB; `TestNamespaceQuotaViolationStore` passed.
- **Cluster (B3): Confirmed — caps** (B3g row 1). Finals L + 0.58 / 1.16 / 2.32 MiB at 64 / 128 / 256 MiB (rejection from the round
  after the crossing; Master decision inside the crossing window); control 298.7 MiB; lag overshoot 16.0 MiB with 5 s chores and
  253.5 MiB (0.99·L) with the default 60 s chores at ≈ 2 MiB/s.
- **Effect:** caps (reactive soft cap; slack = write rate × detection lag). **Outcome class: true positive.**
- Not exercised: the "insufficient reports" path, bulk loads, snapshot bytes, HDFS. Findings: the observer re-writes every table's
  snapshot and logs INFO at every chore while a namespace stays in violation; the Master JMX namespace overview keeps dropped
  namespaces; the decision line prints `Optional[NO_INSERTS]`.
