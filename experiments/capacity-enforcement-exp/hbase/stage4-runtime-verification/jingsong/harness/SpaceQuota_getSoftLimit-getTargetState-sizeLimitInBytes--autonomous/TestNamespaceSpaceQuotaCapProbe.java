/*
 * Stage-4 probe, case SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous (order 62).
 * B2c of the case file as amended (A1-A4): the filed sketch, with
 *  - instcheck(): a pre-freeze instrument check (L = 2 MiB namespace + 3-round control), never a reading of the probe;
 *  - per-action accepted/rejected counts from RetriesExhaustedWithDetailsException;
 *  - an ENV line (JDK, heap, chores, compaction, split policy) and an NSQEND line per namespace;
 *  - lines printed to stdout with a fixed prefix (surefire -output.txt), and to the log.
 * No other change to the workload, waits or observables.
 */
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
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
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
  private static long T0;

  private static void out(String s) {
    System.out.println(s);
    System.out.flush();
    LOG.info(s);
  }

  @BeforeAll
  public static void up() throws Exception {
    Configuration c = UTIL.getConfiguration();
    SpaceQuotaHelperForTests.updateConfigForQuotas(c);           // 1 s chores, quota enabled
    c.setBoolean("hbase.regionserver.compaction.enabled", false);
    c.set("hbase.regionserver.region.split.policy", DisabledRegionSplitPolicy.class.getName());
    UTIL.startMiniCluster(1);
    UTIL.waitTableAvailable(QuotaUtil.QUOTA_TABLE_NAME);          // hbase:quota online
    T0 = System.currentTimeMillis();
    Configuration rc = UTIL.getHBaseCluster().getRegionServer(0).getConfiguration();
    out("ENV java=" + System.getProperty("java.version") + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " quotaEnabled=" + rc.getBoolean(QuotaUtil.QUOTA_CONF_KEY, false)
      + " fsChore=" + rc.get(FileSystemUtilizationChore.FS_UTILIZATION_CHORE_PERIOD_KEY)
      + " reportChore=" + rc.get(RegionSizeReportingChore.REGION_SIZE_REPORTING_CHORE_PERIOD_KEY)
      + " observerChore=" + rc.get(QuotaObserverChore.QUOTA_OBSERVER_CHORE_PERIOD_KEY)
      + " refresherChore=" + rc.get(SpaceQuotaRefresherChore.POLICY_REFRESHER_CHORE_PERIOD_KEY)
      + " compactionEnabled=" + rc.get("hbase.regionserver.compaction.enabled")
      + " splitPolicy=" + rc.get("hbase.regionserver.region.split.policy")
      + " fs=" + UTIL.getTestFileSystem().getUri() + " epochMs=" + T0);
  }

  @AfterAll
  public static void down() throws Exception { UTIL.shutdownMiniCluster(); }

  /** The frozen probe (B2b-B2e). */
  @Test
  public void probe() throws Exception {
    for (long mb : new long[] { 4, 8, 16 }) run("capns" + mb, mb * 1024 * 1024, MAX_ROUNDS);
    run("freens", -1, MAX_ROUNDS);                                // control: no quota
  }

  /** Pre-freeze instrument check (A4): exercises every observable and the analysis script once. */
  @Test
  public void instcheck() throws Exception {
    run("icns2", 2L * 1024 * 1024, 8);
    run("icfree", -1, 5);
  }

  private void run(String ns, long limit, int maxRounds) throws Exception {
    Admin admin = UTIL.getAdmin();
    admin.createNamespace(NamespaceDescriptor.create(ns).build());
    TableName[] tns = { TableName.valueOf(ns, "t1"), TableName.valueOf(ns, "t2") };
    for (TableName tn : tns) admin.createTable(TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build(), SPLITS);
    if (limit > 0) admin.setQuota(QuotaSettingsFactory.limitNamespaceSpace(ns, limit,
      SpaceViolationPolicy.NO_INSERTS));
    int nreg = 0;
    for (TableName tn : tns) nreg += UTIL.getHBaseCluster().getRegions(tn).size();
    out("NSQSTART," + ns + "," + limit + ",regions=" + nreg + ",t=" + (System.currentTimeMillis() - T0));
    QuotaObserverChore chore = UTIL.getHBaseCluster().getMaster().getQuotaObserverChore();
    int fullRejects = 0;
    long direct = 0, fsLen = 0;
    SpaceQuotaSnapshot s = null;
    String target = "";
    int r;
    for (r = 1; r <= maxRounds && fullRejects < 5; r++) {
      int acc = 0, rej = 0; String why = "";
      for (int t = 0; t < 2; t++) {
        List<Put> ps = new ArrayList<>();
        for (int i = 0; i < PUTS / 2; i++) {
          byte[] v = new byte[VALUE]; rnd.nextBytes(v);
          ps.add(new Put(Bytes.toBytes(new StringBuilder(String.format("%08d", row++))
            .reverse().toString())).addColumn(F, Bytes.toBytes("q"), v));
        }
        try (Table tb = UTIL.getConnection().getTable(tns[t])) { tb.put(ps); acc += ps.size(); }
        catch (RetriesExhaustedWithDetailsException e) {
          int n = e.getNumExceptions(); rej += n; acc += ps.size() - n; why = String.valueOf(e.getMessage());
        }
        catch (java.io.IOException e) { rej += ps.size(); why = String.valueOf(e.getMessage()); }
      }
      for (TableName tn : tns) admin.flush(tn);
      direct = directHFileBytes(tns);
      long deadline = System.currentTimeMillis() + 30_000;
      s = null;
      boolean synced = limit <= 0;
      while (limit > 0 && System.currentTimeMillis() < deadline) {
        s = chore.getNamespaceQuotaSnapshots().get(ns);
        if (s != null && s.getUsage() == direct) { synced = true; break; }
        Thread.sleep(250);
      }
      Thread.sleep(3000);
      target = "";
      if (limit > 0) {                                            // the check's own operands, fresh
        QuotaSnapshotStore<String> st = chore.getNamespaceSnapshotStore();
        SpaceQuota q = st.getSpaceQuota(ns);
        SpaceQuotaSnapshot ts = st.getTargetState(ns, q);
        target = ts.getUsage() + "/" + ts.getLimit() + "/" + ts.getQuotaStatus().isInViolation();
      }
      fsLen = UTIL.getTestFileSystem().getContentSummary(
        new Path(CommonFSUtils.getRootDir(UTIL.getConfiguration()), "data/" + ns)).getLength();
      String rs = "";
      Map<TableName, SpaceQuotaSnapshot> rsSnaps = UTIL.getHBaseCluster().getRegionServer(0)
        .getRegionServerSpaceQuotaManager().copyQuotaSnapshots();
      for (TableName tn : tns) {
        SpaceQuotaSnapshot x = rsSnaps.get(tn);
        rs += (x == null ? "none" : x.getQuotaStatus().isInViolation()) + ";";
      }
      out("NSQ," + ns + "," + limit + "," + r + "," + acc + "," + rej + "," + direct + ","
        + (s == null ? -1 : s.getUsage()) + "," + target + "," + fsLen + ","
        + why.replace(',', ';').replace('\n', ' ').replace('\r', ' ') + ",synced=" + synced
        + ",rsViolation=" + rs + ",t=" + (System.currentTimeMillis() - T0));
      fullRejects = (acc == 0) ? fullRejects + 1 : 0;
    }
    out("NSQEND," + ns + "," + limit + "," + (r - 1) + "," + direct + ","
      + (s == null ? -1 : s.getUsage()) + "," + target + "," + fsLen + ",t="
      + (System.currentTimeMillis() - T0));
  }

  private long directHFileBytes(TableName[] tns) {
    long sum = 0;
    for (TableName tn : tns)
      for (HRegion r : UTIL.getHBaseCluster().getRegions(tn))
        for (HStore s : r.getStores()) sum += s.getHFilesSize();
    return sum;
  }
}
