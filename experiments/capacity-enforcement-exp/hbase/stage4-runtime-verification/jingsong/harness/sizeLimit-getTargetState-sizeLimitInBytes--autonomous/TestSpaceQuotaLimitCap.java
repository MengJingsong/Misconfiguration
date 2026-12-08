/*
 * Stage-4 harness, case sizeLimit-getTargetState-sizeLimitInBytes--autonomous (o15).
 * B2 of the case file as amended A1-A5 (2026-12-08). Not upstream code; runs from a per-case source copy only.
 * Mini cluster: 1 master, 1 RegionServer, MiniDFS; all quota chores at 1 s (SpaceQuotaHelperForTests.updateConfigForQuotas).
 * Every table: family f, no compression, no encoding, compactions disabled, DisabledRegionSplitPolicy, one region.
 * Prints ENV / TABLE / SNAP / POLL / BATCH / FINAL / POST / RESULT / BULK lines; the verdict is computed from them by
 * analyze.py. Only set-up conditions are asserted.
 */
package org.apache.hadoop.hbase.quotas;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.atomic.AtomicBoolean;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.ContentSummary;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RetriesExhaustedWithDetailsException;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.io.compress.Compression;
import org.apache.hadoop.hbase.io.encoding.DataBlockEncoding;
import org.apache.hadoop.hbase.io.hfile.HFile;
import org.apache.hadoop.hbase.io.hfile.HFileContext;
import org.apache.hadoop.hbase.io.hfile.HFileContextBuilder;
import org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy;
import org.apache.hadoop.hbase.regionserver.HRegionServer;
import org.apache.hadoop.hbase.regionserver.HStoreFile;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.tool.BulkLoadHFiles;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.MethodName.class)
public class TestSpaceQuotaLimitCap {
  private static final HBaseTestingUtility U = new HBaseTestingUtility();
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final long MIB = 1024L * 1024L;
  static final int VAL = 65536, PER_BATCH = 16;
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
    Configuration conf = U.getConfiguration();
    SpaceQuotaHelperForTests.updateConfigForQuotas(conf);
    U.startMiniCluster(1);
    U.waitTableAvailable(QuotaUtil.QUOTA_TABLE_NAME);
    T0 = System.currentTimeMillis();
    p("ENV t0EpochMs=%d java=%s maxHeap=%d quotaEnabled=%s fsChore=%s observer=%s refresher=%s report=%s fs=%s",
      T0, System.getProperty("java.version"), Runtime.getRuntime().maxMemory(),
      conf.get(QuotaUtil.QUOTA_CONF_KEY), conf.get(FileSystemUtilizationChore.FS_UTILIZATION_CHORE_PERIOD_KEY),
      conf.get(QuotaObserverChore.QUOTA_OBSERVER_CHORE_PERIOD_KEY),
      conf.get(SpaceQuotaRefresherChore.POLICY_REFRESHER_CHORE_PERIOD_KEY),
      conf.get(RegionSizeReportingChore.REGION_SIZE_REPORTING_CHORE_PERIOD_KEY),
      U.getTestFileSystem().getUri());
  }

  @AfterAll
  public static void tearDown() throws Exception {
    U.shutdownMiniCluster();
  }

  static Admin admin() throws Exception {
    return U.getAdmin();
  }

  static TableName create(String name) throws Exception {
    TableName tn = TableName.valueOf(name);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(F)
        .setCompressionType(Compression.Algorithm.NONE).setDataBlockEncoding(DataBlockEncoding.NONE).build())
      .setCompactionEnabled(false).setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build();
    admin().createTable(td);
    U.waitTableAvailable(tn);
    p("TABLE %s t=%s regions=%d desc=%s", name, t(), admin().getRegions(tn).size(), td);
    return tn;
  }

  static void setQuota(TableName tn, long limit) throws Exception {
    admin().setQuota(QuotaSettingsFactory.limitTableSpace(tn, limit, SpaceViolationPolicy.NO_INSERTS));
    p("QUOTA %s t=%s limit=%d policy=NO_INSERTS", tn, t(), limit);
  }

  /** U8: wait until the Master snapshot (built at TableQuotaSnapshotStore.java:108) carries limit == L */
  static boolean waitMasterSnapshot(TableName tn, long limit) throws Exception {
    long end = System.currentTimeMillis() + 30000;
    while (System.currentTimeMillis() < end) {
      SpaceQuotaSnapshotView s = admin().getCurrentSpaceQuotaSnapshot(tn);
      if (s != null && s.getLimit() == limit) {
        p("SNAP %s t=%s usage=%d limit=%d inViolation=%s", tn, t(), s.getUsage(), s.getLimit(),
          s.getQuotaStatus().isInViolation());
        return true;
      }
      Thread.sleep(250);
    }
    p("SNAP %s t=%s TIMEOUT", tn, t());
    return false;
  }

  static SpaceQuotaSnapshot rsSnapshot(TableName tn) {
    HRegionServer rs = U.getMiniHBaseCluster().getRegionServer(0);
    return rs.getRegionServerSpaceQuotaManager().copyQuotaSnapshots().get(tn);
  }

  /** Ground truth on the MiniDFS: [HFile bytes under <table>/<region>/f/, number of HFiles] */
  static long[] hfiles(TableName tn) throws Exception {
    FileSystem fs = U.getTestFileSystem();
    Path td = CommonFSUtils.getTableDir(CommonFSUtils.getRootDir(U.getConfiguration()), tn);
    long sum = 0, n = 0;
    for (FileStatus rd : fs.listStatus(td)) {
      if (!rd.isDirectory() || rd.getPath().getName().startsWith(".")) continue;
      Path fam = new Path(rd.getPath(), "f");
      if (!fs.exists(fam)) continue;
      for (FileStatus f : fs.listStatus(fam)) {
        if (f.isFile() && !f.getPath().getName().startsWith(".")) {
          sum += f.getLen();
          n++;
        }
      }
    }
    return new long[] { sum, n };
  }

  static long contentSummary(TableName tn) throws Exception {
    FileSystem fs = U.getTestFileSystem();
    Path td = CommonFSUtils.getTableDir(CommonFSUtils.getRootDir(U.getConfiguration()), tn);
    ContentSummary cs = fs.getContentSummary(td);
    return cs.getLength();
  }

  static String chain(Throwable e) {
    StringBuilder sb = new StringBuilder();
    for (Throwable c = e; c != null; c = c.getCause()) {
      sb.append(c.getClass().getSimpleName()).append(':')
        .append(String.valueOf(c.getMessage()).replace('\n', ' ')
          .substring(0, Math.min(160, String.valueOf(c.getMessage()).length()))).append(" | ");
      if (c instanceof RetriesExhaustedWithDetailsException) {
        RetriesExhaustedWithDetailsException r = (RetriesExhaustedWithDetailsException) c;
        for (int i = 0; i < r.getNumExceptions() && i < 2; i++) {
          sb.append("cause[").append(i).append("]=").append(chain(r.getCause(i)));
        }
      }
      if (c.getCause() == c) break;
    }
    return sb.toString();
  }

  static boolean quotaRejection(Throwable e) {
    String s = chain(e);
    return s.contains("SpaceLimitingException") || s.contains("disallowed due to a space quota")
      || s.contains("exceed the limits of a space quota");
  }

  /** B2d: Master snapshot every 500 ms from a second thread */
  static class Poller extends Thread {
    final TableName tn;
    final AtomicBoolean stop = new AtomicBoolean();

    Poller(TableName tn) {
      this.tn = tn;
      setDaemon(true);
    }

    @Override
    public void run() {
      try (Admin a = U.getConnection().getAdmin()) {
        while (!stop.get()) {
          try {
            SpaceQuotaSnapshotView s = a.getCurrentSpaceQuotaSnapshot(tn);
            if (s == null) p("POLL %s t=%s null", tn, t());
            else p("POLL %s t=%s usage=%d limit=%d inViolation=%s", tn, t(), s.getUsage(), s.getLimit(),
              s.getQuotaStatus().isInViolation());
          } catch (Exception e) {
            p("POLL %s t=%s error=%s", tn, t(), e);
          }
          Thread.sleep(500);
        }
      } catch (Exception e) {
        p("POLL %s t=%s stopped=%s", tn, t(), e);
      }
    }

    void halt() throws InterruptedException {
      stop.set(true);
      join(5000);
    }
  }

  static class W {
    int accepted, rejectedAt = -1, row;
    String firstRejT = "-", lastHfileBeforeRej = "-", rejChain = "-";
    boolean otherError;
    final Random rnd = new Random(42);
  }

  /** B2c writer: batches of 16 Puts of one 64 KiB value; optional flush after each; 500 ms pause */
  static void write(TableName tn, String tag, W w, int maxBatches, boolean flushEach) throws Exception {
    try (Table table = U.getConnection().getTable(tn)) {
      for (int b = 1; b <= maxBatches; b++) {
        List<Put> puts = new ArrayList<>(PER_BATCH);
        for (int k = 0; k < PER_BATCH; k++) {
          byte[] v = new byte[VAL];
          w.rnd.nextBytes(v);
          puts.add(new Put(Bytes.toBytes(String.format("r%08d", w.row++))).addColumn(F, Q, v));
        }
        try {
          table.put(puts);
          w.accepted++;
          String hf = "-";
          if (flushEach) {
            admin().flush(tn);
            long[] h = hfiles(tn);
            hf = h[0] + " files=" + h[1];
            w.lastHfileBeforeRej = Long.toString(h[0]);
          }
          p("BATCH %s %s b=%d ok t=%s accepted=%d hfile=%s", tn, tag, b, t(), w.accepted, hf);
        } catch (Exception e) {
          String c = chain(e);
          p("BATCH %s %s b=%d REJ t=%s quota=%s chain=%s", tn, tag, b, t(), quotaRejection(e), c);
          w.rejectedAt = b;
          w.firstRejT = t();
          w.rejChain = c;
          w.otherError = !quotaRejection(e);
          return;
        }
        Thread.sleep(500);
      }
    }
  }

  static String finalReadings(TableName tn, String tag) throws Exception {
    Thread.sleep(10000);
    admin().flush(tn);
    Thread.sleep(5000);
    SpaceQuotaSnapshotView s = admin().getCurrentSpaceQuotaSnapshot(tn);
    SpaceQuotaSnapshot r = rsSnapshot(tn);
    long[] h = hfiles(tn);
    long cs = contentSummary(tn);
    String line = String.format("FINAL %s %s t=%s usage=%s limit=%s inViolation=%s rsUsage=%s rsInViolation=%s hfile=%d "
      + "files=%d contentSummary=%d", tn, tag, t(), s == null ? "-" : s.getUsage(), s == null ? "-" : s.getLimit(),
      s == null ? "-" : s.getQuotaStatus().isInViolation(), r == null ? "-" : r.getUsage(),
      r == null ? "-" : r.getQuotaStatus().isInViolation(), h[0], h[1], cs);
    p("%s", line);
    return line;
  }

  static void postPuts(TableName tn, String tag) throws Exception {
    try (Table table = U.getConnection().getTable(tn)) {
      for (int i = 1; i <= 3; i++) {
        try {
          table.put(new Put(Bytes.toBytes("x" + i)).addColumn(F, Q, Bytes.toBytes("v")));
          p("POST %s %s i=%d accepted t=%s", tn, tag, i, t());
        } catch (Exception e) {
          p("POST %s %s i=%d rejected t=%s quota=%s chain=%s", tn, tag, i, t(), quotaRejection(e), chain(e));
        }
      }
    }
  }

  void runCap(long limitMiB) throws Exception {
    long L = limitMiB * MIB;
    String tag = "cap_" + limitMiB + "m";
    TableName tn = create(tag);
    setQuota(tn, L);
    assertTrue(waitMasterSnapshot(tn, L), "U8: Master snapshot with limit L");
    int maxBatches = (int) Math.max(4 * limitMiB, limitMiB + 24);
    p("START %s %s L=%d W=%d t=%s", tn, tag, L, maxBatches * MIB, t());
    Poller poll = new Poller(tn);
    poll.start();
    W w = new W();
    write(tn, tag, w, maxBatches, true);
    p("STOP %s %s t=%s accepted=%d rejectedAt=%d", tn, tag, t(), w.accepted, w.rejectedAt);
    finalReadings(tn, tag);
    postPuts(tn, tag);
    poll.halt();
    p("RESULT %s %s L=%d W=%d accepted=%d acceptedBytes=%d rejectedAt=%d firstRejT=%s hfileBeforeRej=%s otherError=%s",
      tn, tag, L, maxBatches * MIB, w.accepted, w.accepted * PER_BATCH * (long) VAL, w.rejectedAt, w.firstRejT,
      w.lastHfileBeforeRej, w.otherError);
  }

  @Test
  public void t1Cap2m() throws Exception {
    runCap(2);
  }

  @Test
  public void t2Cap8m() throws Exception {
    runCap(8);
  }

  @Test
  public void t3Cap32m() throws Exception {
    runCap(32);
  }

  /** B2e step 3 as amended A2 (4): 32 unflushed batches, explicit flush, keep writing until rejection (<= 20) */
  @Test
  public void t4NoFlush() throws Exception {
    long L = 8 * MIB;
    String tag = "noflush_8m";
    TableName tn = create(tag);
    setQuota(tn, L);
    assertTrue(waitMasterSnapshot(tn, L), "U8: Master snapshot with limit L");
    p("START %s %s L=%d W=%d t=%s", tn, tag, L, 32 * MIB, t());
    Poller poll = new Poller(tn);
    poll.start();
    W w = new W();
    write(tn, tag + "-pre", w, 32, false);
    int pre = w.accepted;
    int preRej = w.rejectedAt;
    long[] h0 = hfiles(tn);
    p("PRE %s t=%s accepted=%d rejectedAt=%d hfile=%d", tn, t(), pre, preRej, h0[0]);
    admin().flush(tn);
    long[] h1 = hfiles(tn);
    p("FLUSH %s t=%s hfile=%d files=%d", tn, t(), h1[0], h1[1]);
    W w2 = new W();
    w2.row = w.row;
    for (int k = 0; k < 10000; k++) w2.rnd.nextInt(); // a different value stream; sizes are what matter
    if (preRej < 0) write(tn, tag + "-post", w2, 20, false);
    p("STOP %s %s t=%s postAccepted=%d postRejectedAt=%d postFirstRejT=%s", tn, tag, t(), w2.accepted, w2.rejectedAt,
      w2.firstRejT);
    finalReadings(tn, tag);
    poll.halt();
    p("RESULT %s %s L=%d preAccepted=%d preRejectedAt=%d postAccepted=%d postRejectedAt=%d postFirstRejT=%s "
      + "hfileAfterFlush=%d otherError=%s", tn, tag, L, pre, preRej, w2.accepted, w2.rejectedAt, w2.firstRejT, h1[0],
      w.otherError || w2.otherError);
  }

  /** B2e step 4: same writer, no quota, W = 32 MiB */
  @Test
  public void t5ControlNoQuota() throws Exception {
    String tag = "ctl";
    TableName tn = create(tag);
    p("START %s %s L=none W=%d t=%s", tn, tag, 32 * MIB, t());
    W w = new W();
    write(tn, tag, w, 32, true);
    finalReadings(tn, tag);
    p("RESULT %s %s W=%d accepted=%d acceptedBytes=%d rejectedAt=%d otherError=%s", tn, tag, 32 * MIB, w.accepted,
      w.accepted * PER_BATCH * (long) VAL, w.rejectedAt, w.otherError);
  }

  static long writeHFile(Path p, String prefix, int n, Random rnd) throws Exception {
    FileSystem fs = U.getTestFileSystem();
    HFileContext ctx =
      new HFileContextBuilder().withBlockSize(65536).withCompression(Compression.Algorithm.NONE).build();
    HFile.Writer wr = HFile.getWriterFactoryNoCache(U.getConfiguration()).withPath(fs, p).withFileContext(ctx).create();
    long ts = System.currentTimeMillis();
    try {
      for (int i = 0; i < n; i++) {
        byte[] v = new byte[VAL];
        rnd.nextBytes(v);
        wr.append(new KeyValue(Bytes.toBytes(String.format("%s%08d", prefix, i)), F, Q, ts, v));
      }
    } finally {
      wr.appendFileInfo(HStoreFile.BULKLOAD_TIME_KEY, Bytes.toBytes(System.currentTimeMillis()));
      wr.close();
    }
    return fs.getFileStatus(p).getLen();
  }

  static String load(TableName tn, String name, Path dir) {
    try {
      Map<?, ?> m = BulkLoadHFiles.create(U.getConfiguration()).bulkLoad(tn, dir);
      return "loaded mapSize=" + (m == null ? -1 : m.size());
    } catch (Throwable e) {
      return "failed quota=" + quotaRejection(e) + " chain=" + chain(e);
    }
  }

  static String rs(TableName tn) {
    SpaceQuotaSnapshot r = rsSnapshot(tn);
    return r == null ? "null" : ("usage=" + r.getUsage() + " limit=" + r.getLimit() + " inViolation="
      + r.getQuotaStatus().isInViolation());
  }

  /** B2e step 5 as amended A3: A (80 cells) accepted, B (80 cells, <= L but > L - usage) rejected, C (32) accepted */
  @Test
  public void t6BulkLoad() throws Exception {
    long L = 8 * MIB;
    String tag = "bl_8m";
    TableName tn = create(tag);
    setQuota(tn, L);
    assertTrue(waitMasterSnapshot(tn, L), "U8: Master snapshot with limit L");
    long end = System.currentTimeMillis() + 30000;
    while (System.currentTimeMillis() < end) {
      SpaceQuotaSnapshot r = rsSnapshot(tn);
      if (r != null && r.getLimit() == L) break;
      Thread.sleep(250);
    }
    p("RSSNAP %s t=%s %s", tn, t(), rs(tn));
    Path base = U.getDataTestDirOnTestFS("bulk_o15");
    Random rnd = new Random(42);
    long lenA = writeHFile(new Path(base, "A/f/hfA"), "a", 80, rnd);
    long lenB = writeHFile(new Path(base, "B/f/hfB"), "b", 80, rnd);
    long lenC = writeHFile(new Path(base, "C/f/hfC"), "c", 32, rnd);
    p("HFILES %s lenA=%d lenB=%d lenC=%d L=%d", tn, lenA, lenB, lenC, L);
    long[] h = hfiles(tn);
    p("BULK %s A t=%s before hfile=%d rs={%s}", tn, t(), h[0], rs(tn));
    p("BULK %s A t=%s result=%s", tn, t(), load(tn, "A", new Path(base, "A")));
    h = hfiles(tn);
    p("BULK %s A t=%s after hfile=%d files=%d", tn, t(), h[0], h[1]);
    end = System.currentTimeMillis() + 30000;
    while (System.currentTimeMillis() < end) {
      SpaceQuotaSnapshot r = rsSnapshot(tn);
      if (r != null && r.getUsage() >= lenA) break;
      Thread.sleep(250);
    }
    p("RSSNAP %s t=%s %s", tn, t(), rs(tn));
    long hb = hfiles(tn)[0];
    p("BULK %s B t=%s before hfile=%d rs={%s}", tn, t(), hb, rs(tn));
    p("BULK %s B t=%s result=%s", tn, t(), load(tn, "B", new Path(base, "B")));
    h = hfiles(tn);
    p("BULK %s B t=%s after hfile=%d files=%d", tn, t(), h[0], h[1]);
    p("BULK %s C t=%s before hfile=%d rs={%s}", tn, t(), h[0], rs(tn));
    p("BULK %s C t=%s result=%s", tn, t(), load(tn, "C", new Path(base, "C")));
    h = hfiles(tn);
    p("BULK %s C t=%s after hfile=%d files=%d", tn, t(), h[0], h[1]);
    Thread.sleep(5000);
    SpaceQuotaSnapshotView s = admin().getCurrentSpaceQuotaSnapshot(tn);
    p("RESULT %s %s L=%d lenA=%d lenB=%d lenC=%d hfileFinal=%d usage=%s rs={%s}", tn, tag, L, lenA, lenB, lenC,
      hfiles(tn)[0], s == null ? "-" : s.getUsage(), rs(tn));
  }
}
