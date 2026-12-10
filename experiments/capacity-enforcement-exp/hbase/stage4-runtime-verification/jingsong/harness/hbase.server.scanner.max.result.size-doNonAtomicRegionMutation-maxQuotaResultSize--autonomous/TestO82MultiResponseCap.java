/*
 * Stage-4 unit probe, order 82, hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize
 * --autonomous (B2 as amended A1-A9, 2026-12-09). Not upstream code: lives only in the per-case source copy.
 *
 * One MiniHBaseCluster (1 RS). Table o82 (family f, DisabledRegionSplitPolicy, coprocessor O82Obs).
 * 400 rows r0000..r0399 with one 65,536 B cell f:q (value filled with (byte) i), plus row "wide" with
 * 64 qualifiers c00..c63 of 65,536 B. One table.get(List<Get>) of all 400 rows per arm.
 *
 * Instruments:
 *  - O82Obs (RegionObserver, same JVM): at preGetOp of every ADMITTED Get it reads the current RpcCall's
 *    getResponseCellSize(), getBlockBytesScanned(), getResponseExceptionSize() -- the two operands that the check at
 *    RSRpcServices.java:823-827 has just compared with L for this action -- and at postGetOp the result's cell bytes
 *    (sum of PrivateCellUtil.estimatedSerializedSizeOf, the addSize() increment) and the block bytes after the Get.
 *    Calls are keyed by the identity of the RpcCall object. A refused action runs no Get, so it is never seen here.
 *  - LARGE_LOG ring buffer (Admin.getLogEntries): per Multi RPC responseSize (pb size + responseCellSize),
 *    blockBytesScanned, multiGetsCount (actions in that request).
 *  - exceptions.multiResponseTooLarge counter delta (one per call that refused, RSRpcServices.java:830-841).
 *  - the effective L: RSRpcServices.maxScannerResultSize read by reflection after each apply.
 *
 * Modes (-Do82.mode): main = start with L = 100 MiB, phases M (memstore), W, F (after flush), L applied online via
 * RSRpcServices.onConfigurationChange(copy) (the update_config path); restart = start with L = 1 MiB set before
 * startMiniCluster, phase M at 1 MiB only, no onConfigurationChange (B2h restart control).
 * -Do82.rows (default 400) and -Do82.lvals (comma list) exist only for the pre-freeze instcheck.
 */
package org.apache.hadoop.hbase.client;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CompatibilityFactory;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.ipc.RpcCall;
import org.apache.hadoop.hbase.ipc.RpcServer;
import org.apache.hadoop.hbase.metrics.BaseSource;
import org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy;
import org.apache.hadoop.hbase.regionserver.HRegionServer;
import org.apache.hadoop.hbase.regionserver.RSRpcServices;
import org.apache.hadoop.hbase.test.MetricsAssertHelper;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(LargeTests.TAG)
@Tag(ClientTests.TAG)
public class TestO82MultiResponseCap {
  static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  static final MetricsAssertHelper METRICS = CompatibilityFactory.getInstance(MetricsAssertHelper.class);
  static final String MODE = System.getProperty("o82.mode", "main");
  static final String OUT = System.getProperty("o82.out", "");
  static final int ROWS = Integer.getInteger("o82.rows", 400);
  static final String LVALS = System.getProperty("o82.lvals", "262144,1048576,4194304,104857600");
  static final long START_L = "restart".equals(MODE) ? 1048576L : 104857600L;
  static final TableName TN = TableName.valueOf("o82");
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");
  static final int VLEN = 65536;
  static PrintWriter pw;

  /** {type 0=pre 1=post, callIdentity, cellSize, blockBytes, excSize, resultBytes, rowHash} */
  public static final ConcurrentLinkedQueue<long[]> REC = new ConcurrentLinkedQueue<>();

  public static class O82Obs implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public void preGetOp(ObserverContext<RegionCoprocessorEnvironment> c, Get get, List<Cell> result)
      throws IOException {
      Optional<RpcCall> oc = RpcServer.getCurrentCall();
      if (!oc.isPresent()) {
        REC.add(new long[] { 0, -1, -1, -1, -1, 0, Bytes.hashCode(get.getRow()) });
        return;
      }
      RpcCall call = oc.get();
      REC.add(new long[] { 0, System.identityHashCode(call), call.getResponseCellSize(),
        call.getBlockBytesScanned(), call.getResponseExceptionSize(), 0, Bytes.hashCode(get.getRow()) });
    }

    @Override
    public void postGetOp(ObserverContext<RegionCoprocessorEnvironment> c, Get get, List<Cell> result)
      throws IOException {
      long rb = 0;
      for (Cell cell : result) {
        rb += PrivateCellUtil.estimatedSerializedSizeOf(cell);
      }
      Optional<RpcCall> oc = RpcServer.getCurrentCall();
      if (!oc.isPresent()) {
        REC.add(new long[] { 1, -1, -1, -1, -1, rb, Bytes.hashCode(get.getRow()) });
        return;
      }
      RpcCall call = oc.get();
      REC.add(new long[] { 1, System.identityHashCode(call), call.getResponseCellSize(),
        call.getBlockBytesScanned(), call.getResponseExceptionSize(), rb, Bytes.hashCode(get.getRow()) });
    }
  }

  static void out(String s) {
    System.out.println(s);
    if (!OUT.isEmpty()) {
      try {
        if (pw == null) {
          pw = new PrintWriter(new FileWriter(OUT, true));
        }
        pw.println(s);
        pw.flush();
      } catch (IOException e) {
        throw new RuntimeException(e);
      }
    }
  }

  @BeforeAll
  public static void setUp() throws Exception {
    Configuration conf = UTIL.getConfiguration();
    conf.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, START_L);
    conf.setBoolean("hbase.regionserver.slowlog.buffer.enabled", true);
    conf.setInt("hbase.regionserver.slowlog.ringbuffer.size", 2048);
    conf.setInt("hbase.ipc.warn.response.size", 1024);
    conf.setBoolean("hbase.quota.enabled", false);
    UTIL.startMiniCluster(1);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
    if (pw != null) {
      pw.close();
    }
  }

  static byte[] row(int i) {
    return Bytes.toBytes(String.format("r%04d", i));
  }

  static long effectiveL(HRegionServer rs) throws Exception {
    Field f = RSRpcServices.class.getDeclaredField("maxScannerResultSize");
    f.setAccessible(true);
    return f.getLong(rs.getRSRpcServices());
  }

  static long counter(HRegionServer rs) {
    BaseSource s = rs.getRpcServer().getMetrics().getMetricsSource();
    return METRICS.getCounter("exceptions.multiResponseTooLarge", s);
  }

  static class Agg {
    long id;
    int admitted;
    long cellBytes;
    long maxCellBefore = -1;
    long maxBlockBefore = -1;
    long maxExcBefore = -1;
    long blockAfter = -1;
  }

  /** Runs one arm; returns nothing, prints ARM / CALL / LL lines. */
  static void arm(Admin admin, Table t, HRegionServer rs, String phase, long lApplied, List<Get> gets,
    boolean apply, int expectRows) throws Exception {
    ServerName sn = rs.getServerName();
    if (apply) {
      Configuration copy = new Configuration(rs.getConfiguration());
      copy.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, lApplied);
      rs.getRSRpcServices().onConfigurationChange(copy);
    }
    long effL = effectiveL(rs);
    Thread.sleep(3000);
    admin.clearSlowLogResponses(Collections.singleton(sn));
    REC.clear();
    long c0 = counter(rs);
    long t0 = System.currentTimeMillis();
    Result[] res = t.get(gets);
    long t1 = System.currentTimeMillis();
    // correctness
    int ok = 0;
    for (int i = 0; i < res.length; i++) {
      Result r = res[i];
      if (r == null || r.isEmpty()) {
        continue;
      }
      byte[] gr = gets.get(i).getRow();
      if (Bytes.equals(gr, Bytes.toBytes("wide"))) {
        if (r.rawCells().length == 64) {
          ok++;
        }
        continue;
      }
      int idx = Integer.parseInt(Bytes.toString(gr).substring(1));
      byte[] v = r.getValue(F, Q);
      if (v != null && v.length == VLEN && v[0] == (byte) idx && v[VLEN - 1] == (byte) idx) {
        ok++;
      }
    }
    Thread.sleep(3000);
    long c1 = counter(rs);
    List<LogEntry> entries = admin.getLogEntries(Collections.singleton(sn), "LARGE_LOG",
      ServerType.REGION_SERVER, 2048, new HashMap<>());
    List<OnlineLogRecord> multi = new ArrayList<>();
    int other = 0;
    for (LogEntry e : entries) {
      OnlineLogRecord o = (OnlineLogRecord) e;
      if ("Multi".equals(o.getMethodName())) {
        multi.add(o);
      } else {
        other++;
      }
    }
    Collections.reverse(multi); // ring returns latest first
    multi.sort((a, b) -> Long.compare(a.getStartTime(), b.getStartTime()));
    // aggregate coprocessor records per call, in first-seen order
    Map<Long, Agg> calls = new LinkedHashMap<>();
    int noCall = 0;
    for (long[] r : REC) {
      if (r[1] == -1) {
        noCall++;
        continue;
      }
      Agg a = calls.computeIfAbsent(r[1], k -> new Agg());
      a.id = r[1];
      if (r[0] == 0) {
        a.admitted++;
        a.maxCellBefore = Math.max(a.maxCellBefore, r[2]);
        a.maxBlockBefore = Math.max(a.maxBlockBefore, r[3]);
        a.maxExcBefore = Math.max(a.maxExcBefore, r[4]);
      } else {
        a.cellBytes += r[5];
        a.blockAfter = Math.max(a.blockAfter, r[3]);
      }
    }
    out(String.format(
      "ARM phase=%s L=%d effL=%d n=%d calls=%d ll=%d llOther=%d dCounter=%d results=%d correct=%d expect=%d noCall=%d ms=%d",
      phase, lApplied, effL, gets.size(), calls.size(), multi.size(), other, c1 - c0, res.length, ok,
      expectRows, noCall, t1 - t0));
    int i = 0;
    for (Agg a : calls.values()) {
      out(String.format(
        "CALL phase=%s L=%d i=%d admitted=%d cellBytes=%d maxCellBefore=%d maxBlockBefore=%d maxExcBefore=%d blockAfter=%d",
        phase, lApplied, i++, a.admitted, a.cellBytes, a.maxCellBefore, a.maxBlockBefore, a.maxExcBefore,
        a.blockAfter));
    }
    i = 0;
    for (OnlineLogRecord o : multi) {
      out(String.format("LL phase=%s L=%d i=%d start=%d responseSize=%d blockBytes=%d multiGets=%d",
        phase, lApplied, i++, o.getStartTime(), o.getResponseSize(), o.getBlockBytesScanned(),
        o.getMultiGetsCount()));
    }
  }

  @Test
  public void testMultiResponseCap() throws Exception {
    out("START mode=" + MODE + " rows=" + ROWS + " startL=" + START_L + " epoch=" + System.currentTimeMillis()
      + " maxHeap=" + Runtime.getRuntime().maxMemory());
    Admin admin = UTIL.getAdmin();
    admin.createTable(TableDescriptorBuilder.newBuilder(TN)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
      .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName())
      .setCoprocessor(O82Obs.class.getName()).build());
    Table t = UTIL.getConnection().getTable(TN);
    List<Put> puts = new ArrayList<>();
    for (int i = 0; i < ROWS; i++) {
      byte[] v = new byte[VLEN];
      java.util.Arrays.fill(v, (byte) i);
      puts.add(new Put(row(i)).addColumn(F, Q, v));
      if (puts.size() == 50) {
        t.put(puts);
        puts.clear();
      }
    }
    if (!puts.isEmpty()) {
      t.put(puts);
    }
    Put wp = new Put(Bytes.toBytes("wide"));
    for (int j = 0; j < 64; j++) {
      byte[] v = new byte[VLEN];
      java.util.Arrays.fill(v, (byte) j);
      wp.addColumn(F, Bytes.toBytes(String.format("c%02d", j)), v);
    }
    t.put(wp);
    HRegionServer rs = UTIL.getHBaseCluster().getRegionServer(0);
    out("REGIONS " + admin.getRegions(TN).size() + " quotaEnabled="
      + rs.getConfiguration().getBoolean("hbase.quota.enabled", false) + " quotaManager="
      + rs.getRegionServerRpcQuotaManager().getClass().getSimpleName());
    List<Get> gets = new ArrayList<>();
    for (int i = 0; i < ROWS; i++) {
      gets.add(new Get(row(i)));
    }
    // discarded warm-up arm (20 rows, start L, no apply)
    arm(admin, t, rs, "WARMUP", START_L, new ArrayList<>(gets.subList(0, Math.min(20, ROWS))), false,
      Math.min(20, ROWS));
    String[] lv = LVALS.split(",");
    if ("restart".equals(MODE)) {
      arm(admin, t, rs, "R", START_L, gets, false, ROWS);
    } else {
      for (String l : lv) {
        arm(admin, t, rs, "M", Long.parseLong(l), gets, true, ROWS);
      }
      List<Get> w = new ArrayList<>();
      w.add(new Get(Bytes.toBytes("wide")));
      w.add(new Get(row(0)));
      w.add(new Get(row(1)));
      arm(admin, t, rs, "W", 262144L, w, true, 3);
      UTIL.flush(TN);
      out("FLUSHED storefiles=" + rs.getRegions(TN).get(0).getStoreFileList(new byte[][] { F }).size()
        + " memstore=" + rs.getRegions(TN).get(0).getMemStoreDataSize());
      for (String l : lv) {
        arm(admin, t, rs, "F", Long.parseLong(l), gets, true, ROWS);
      }
    }
    out("END epoch=" + System.currentTimeMillis());
    t.close();
  }
}
