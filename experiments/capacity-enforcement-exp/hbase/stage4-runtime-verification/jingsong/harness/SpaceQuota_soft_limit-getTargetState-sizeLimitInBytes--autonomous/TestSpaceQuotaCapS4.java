/*
 * Stage-4 harness, case SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous (o63).
 * B2 of the case file as amended A1-A3 (2026-12-08). Not upstream code; runs from a per-case source copy only.
 * Mini cluster: 1 master, 1 RegionServer, MiniDFS; every quota chore at 1 s (SpaceQuotaHelperForTests.updateConfigForQuotas),
 * hbase.hstore.blockingStoreFiles=1000. Every table: one family f, no compression/encoding, compactions disabled,
 * DisabledRegionSplitPolicy (A2). One batch = 10 Puts of one 102,400-byte Random(42) value, table.put(List), admin.flush.
 * Prints ENV / START / CSV / REJ / FINAL lines; analyze.py turns them into the frozen bands. Only set-up is asserted.
 * Env S4_MODE=instcheck runs the small pre-freeze arms (sync L=1 MiB, free L=1 MiB, noQuota 4 batches) instead.
 */
package org.apache.hadoop.hbase.quotas;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.io.compress.Compression;
import org.apache.hadoop.hbase.io.encoding.DataBlockEncoding;
import org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy;
import org.apache.hadoop.hbase.regionserver.HRegion;
import org.apache.hadoop.hbase.regionserver.HStore;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.apache.hadoop.util.StringUtils;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(LargeTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestSpaceQuotaCapS4 {
  private static final HBaseTestingUtility TEST_UTIL = new HBaseTestingUtility();
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int VAL = 102400, PER_BATCH = 10, MAX_BATCHES = 48;
  static final boolean IC = "instcheck".equals(System.getenv("S4_MODE"));
  static long T0;

  static String t() {
    return String.format("%.3f", (System.currentTimeMillis() - T0) / 1000.0);
  }

  static void p(String fmt, Object... a) {
    System.out.printf(fmt + "%n", a);
    System.out.flush();
  }

  @BeforeAll
  public static void setUp() throws Exception {
    Configuration conf = TEST_UTIL.getConfiguration();
    SpaceQuotaHelperForTests.updateConfigForQuotas(conf);
    conf.setInt("hbase.hstore.blockingStoreFiles", 1000);
    TEST_UTIL.startMiniCluster(1);
    TEST_UTIL.waitTableAvailable(QuotaUtil.QUOTA_TABLE_NAME);
    T0 = System.currentTimeMillis();
    p("ENV t0EpochMs=%d mode=%s java=%s maxHeap=%d quotaEnabled=%s report=%s observer=%s refresher=%s fsChore=%s "
      + "blockingStoreFiles=%s fs=%s", T0, IC ? "instcheck" : "run", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), conf.get(QuotaUtil.QUOTA_CONF_KEY),
      conf.get(RegionSizeReportingChore.REGION_SIZE_REPORTING_CHORE_PERIOD_KEY),
      conf.get(QuotaObserverChore.QUOTA_OBSERVER_CHORE_PERIOD_KEY),
      conf.get(SpaceQuotaRefresherChore.POLICY_REFRESHER_CHORE_PERIOD_KEY),
      conf.get(FileSystemUtilizationChore.FS_UTILIZATION_CHORE_PERIOD_KEY),
      conf.get("hbase.hstore.blockingStoreFiles"), TEST_UTIL.getTestFileSystem().getUri());
  }

  @AfterAll
  public static void tearDown() throws Exception {
    TEST_UTIL.shutdownMiniCluster();
  }

  static Admin admin() throws Exception {
    return TEST_UTIL.getAdmin();
  }

  /** A2: one family f, no compression/encoding, compactions disabled, no splits (one region). */
  static TableName create(String name) throws Exception {
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(F)
        .setCompressionType(Compression.Algorithm.NONE).setDataBlockEncoding(DataBlockEncoding.NONE).build())
      .setCompactionEnabled(false).setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build();
    admin().createTable(td);
    TEST_UTIL.waitTableAvailable(tn);
    p("TABLE %s t=%s regions=%d desc=%s", name, t(), admin().getRegions(tn).size(), td);
    return tn;
  }

  /** B2d hfileBytes: sum over the table's regions of sum store.getHFilesSize() (the RS value that feeds sum). */
  static long hfileBytes(TableName tn) {
    long s = 0;
    for (HRegion r : TEST_UTIL.getHBaseCluster().getRegions(tn)) {
      for (HStore st : r.getStores()) {
        s += st.getHFilesSize();
      }
    }
    return s;
  }

  /** B2d final: FileSystem walk of the table dir, files under * /f/ *, excluding .tmp and .crc. [bytes, files] */
  static long[] fsWalk(TableName tn) throws Exception {
    FileSystem fs = TEST_UTIL.getTestFileSystem();
    Path td = CommonFSUtils.getTableDir(CommonFSUtils.getRootDir(TEST_UTIL.getConfiguration()), tn);
    long sum = 0, n = 0;
    for (FileStatus rd : fs.listStatus(td)) {
      if (!rd.isDirectory()) continue;
      Path fam = new Path(rd.getPath(), "f");
      if (!fs.exists(fam)) continue;
      for (FileStatus f : fs.listStatus(fam)) {
        String nm = f.getPath().getName();
        if (f.isFile() && !nm.endsWith(".crc") && !nm.equals(".tmp")) {
          sum += f.getLen();
          n++;
        }
      }
    }
    return new long[] { sum, n };
  }

  static String snap(TableName tn) {
    try {
      SpaceQuotaSnapshotView s = admin().getCurrentSpaceQuotaSnapshot(tn);
      if (s == null) return "-,-,-";
      return s.getUsage() + "," + s.getLimit() + "," + s.getQuotaStatus().isInViolation();
    } catch (Exception e) {
      return "ERR,ERR,ERR";
    }
  }

  static long usage(TableName tn) throws Exception {
    SpaceQuotaSnapshotView s = admin().getCurrentSpaceQuotaSnapshot(tn);
    return s == null ? Long.MIN_VALUE : s.getUsage();
  }

  /** B2d rejected: IOException whose stringifyException contains NO_INSERTS or SpaceLimitingException. */
  static boolean quotaText(String s) {
    return s.contains("NO_INSERTS") || s.contains("SpaceLimitingException");
  }

  /**
   * B2e runCap. mode: sync | free | none. L <= 0: no quota. CSV row after every batch:
   * mode,L,batch,acceptedValueBytes,hfileBytes,usage,limit,inViolation,rejected (+ t, sync wait ms).
   */
  void runCap(String name, String mode, long L, int maxBatches) throws Exception {
    TableName tn = create(name);
    if (L > 0) {
      admin().setQuota(QuotaSettingsFactory.limitTableSpace(tn, L, SpaceViolationPolicy.NO_INSERTS));
    }
    p("START %s mode=%s L=%d maxBatches=%d t=%s", name, mode, L, maxBatches, t());
    Random rnd = new Random(42);
    long accepted = 0;
    int row = 0;
    try (Table table = TEST_UTIL.getConnection().getTable(tn)) {
      for (int b = 1; b <= maxBatches; b++) {
        List<Put> list = new ArrayList<>(PER_BATCH);
        for (int i = 0; i < PER_BATCH; i++) {
          byte[] v = new byte[VAL];
          rnd.nextBytes(v);
          list.add(new Put(Bytes.toBytes(String.format("%012d", row++))).addColumn(F, Q, v));
        }
        try {
          table.put(list);
        } catch (Exception e) {
          String s = StringUtils.stringifyException(e);
          p("CSV %s,%s,%d,%d,%d,%d,%s,true t=%s quota=%s", name, mode, L, b, accepted, hfileBytes(tn), snap(tn), t(),
            quotaText(s));
          p("REJ %s b=%d t=%s text=%s", name, b, t(), s.replace('\n', ' ').substring(0, Math.min(600, s.length())));
          break;
        }
        accepted += (long) PER_BATCH * VAL;
        admin().flush(tn);
        long hb = hfileBytes(tn);
        long waited = 0;
        if ("sync".equals(mode)) {
          final long target = hb;
          waited = TEST_UTIL.waitFor(30000, 200, false, () -> usage(tn) == target);
          long hb2 = hfileBytes(tn);
          String sn = snap(tn); // the synced row: read before the 3 s refresher allowance
          p("CSV %s,%s,%d,%d,%d,%d,%s,false t=%s syncWaitMs=%d hfileAfterWait=%d", name, mode, L, b, accepted, hb, sn,
            t(), waited, hb2);
          Thread.sleep(3000);
        } else {
          Thread.sleep("free".equals(mode) ? 1000 : 3000);
          p("CSV %s,%s,%d,%d,%d,%d,%s,false t=%s", name, mode, L, b, accepted, hb, snap(tn), t());
        }
      }
    }
    Thread.sleep(5000);
    admin().flush(tn);
    long[] w = fsWalk(tn);
    p("FINAL %s mode=%s L=%d t=%s acceptedValueBytes=%d hfileBytes=%d fsBytes=%d fsFiles=%d snap=%s", name, mode, L,
      t(), accepted, hfileBytes(tn), w[0], w[1], snap(tn));
    if (L > 0) admin().setQuota(QuotaSettingsFactory.removeTableSpaceLimit(tn));
    admin().disableTable(tn);
    admin().deleteTable(tn);
    assertTrue(true);
  }

  static final long MIB = 1024L * 1024L;

  @Test
  @Order(1)
  public void sync2MiB() throws Exception {
    if (IC) runCap("ic_sync1m", "sync", 1 * MIB, MAX_BATCHES);
    else runCap("sync2m", "sync", 2 * MIB, MAX_BATCHES);
  }

  @Test
  @Order(2)
  public void sync8MiB() throws Exception {
    if (!IC) runCap("sync8m", "sync", 8 * MIB, MAX_BATCHES);
  }

  @Test
  @Order(3)
  public void sync32MiB() throws Exception {
    if (!IC) runCap("sync32m", "sync", 32 * MIB, MAX_BATCHES);
  }

  @Test
  @Order(4)
  public void free8MiB() throws Exception {
    if (IC) runCap("ic_free1m", "free", 1 * MIB, MAX_BATCHES);
    else runCap("free8m", "free", 8 * MIB, MAX_BATCHES);
  }

  @Test
  @Order(5)
  public void noQuota() throws Exception {
    if (IC) runCap("ic_none", "none", 0, 4);
    else runCap("none", "none", 0, MAX_BATCHES);
  }
}
