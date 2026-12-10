/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), queue order 83, case
 * hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous, unit tier B2 as amended
 * (A1-A4, 2026-12-10). The case file's B2e test with the amendments: JUnit 5 (HBase 2.6.7), MediumTests tag (runs
 * with -Dtest, no -PrunAllTests), readings written to target/sms-readings.txt, every arm run before any check (the
 * only assertion, all cells returned in every arm, is checked at the very end), the server key set online with
 * RSRpcServices.onConfigurationChange and read back by reflection in every arm.
 * Env CAPPROBE_MODE=instcheck runs a small pre-freeze instrument check (200 rows, 60-cell wide row, 5 arms).
 * Not upstream code. Copied into hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/ of a per-case copy.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import java.util.Random;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CompareOperator;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.client.metrics.ScanMetrics;
import org.apache.hadoop.hbase.coprocessor.CoprocessorHost;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestServerScannerMaxResultSizeCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final boolean INSTCHECK = "instcheck".equals(System.getenv("CAPPROBE_MODE"));
  private static final int ROWS = INSTCHECK ? 200 : 2000;
  private static final int WIDE = INSTCHECK ? 60 : 500;
  private static final TableName T = TableName.valueOf("capProbe");
  private static final TableName TW = TableName.valueOf("capProbeWide");
  private static final byte[] F = Bytes.toBytes("f");
  private static final long DEFAULT_L = 104857600L;
  static final List<long[]> CALLS = Collections.synchronizedList(new ArrayList<>());
  static final List<String> CLASSES = Collections.synchronizedList(new ArrayList<>());
  static PrintWriter OUT;
  static final List<String> PROBLEMS = new ArrayList<>();
  static byte[] wideQ0Value;

  static void out(String s) {
    System.out.println("SMS " + s);
    OUT.println(s);
    OUT.flush();
  }

  /** Per postScannerNext (one per scan RPC) of a capProbe* table: sum cell.heapSize(), serialized, cells. */
  public static final class SizeRecorder implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public boolean postScannerNext(ObserverContext<RegionCoprocessorEnvironment> c,
      InternalScanner s, List<Result> results, int limit, boolean hasNext) {
      String tn = c.getEnvironment().getRegionInfo().getTable().getNameAsString();
      if (!tn.startsWith("capProbe")) {
        return hasNext;
      }
      long heap = 0, data = 0, cells = 0, maxCell = 0;
      for (Result r : results) {
        for (Cell cell : r.rawCells()) {
          heap += cell.heapSize();
          data += PrivateCellUtil.estimatedSerializedSizeOf(cell);
          maxCell = Math.max(maxCell, cell.heapSize());
          cells++;
          if (CLASSES.size() < 2) {
            CLASSES.add(cell.getClass().getName() + ":" + cell.heapSize());
          }
        }
      }
      if (cells > 0) {
        CALLS.add(new long[] { heap, data, cells, results.size(), maxCell, hasNext ? 1 : 0 });
      }
      return hasNext;
    }
  }

  static HRegionServer rs() {
    return UTIL.getMiniHBaseCluster().getRegionServer(0);
  }

  static long serverL() throws Exception {
    Field f = RSRpcServices.class.getDeclaredField("maxScannerResultSize");
    f.setAccessible(true);
    return f.getLong(rs().getRSRpcServices());
  }

  /** B2b: the update_config code path (RSRpcServices.onConfigurationChange). */
  static void setServerL(long l) throws Exception {
    Configuration c = new Configuration(rs().getConfiguration());
    c.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, l);
    rs().getRSRpcServices().onConfigurationChange(c);
  }

  @BeforeAll
  static void setUp() throws Exception {
    new File("target").mkdirs();
    OUT = new PrintWriter(new FileWriter("target/sms-readings.txt", false));
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV mode=" + (INSTCHECK ? "instcheck" : "run") + " maxMemory=" + Runtime.getRuntime().maxMemory()
      + " gcs=" + gcs + " java=" + System.getProperty("java.version"));
    UTIL.getConfiguration().set(CoprocessorHost.REGION_COPROCESSOR_CONF_KEY, SizeRecorder.class.getName());
    UTIL.startMiniCluster(1);
    Configuration c = UTIL.getConfiguration();
    out("CONF serverKey=" + c.getLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, -1)
      + " clientKey=" + c.get(HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY) + " preadMaxBytes="
      + c.get("hbase.storescanner.pread.max.bytes") + " mslab=" + c.get("hbase.hregion.memstore.mslab.enabled")
      + " flushSize=" + c.get("hbase.hregion.memstore.flush.size") + " quota=" + c.get("hbase.quota.enabled"));
    for (TableName tn : new TableName[] { T, TW }) {
      TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
        .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build();
      UTIL.getAdmin().createTable(td);
    }
    Random rnd = new Random(83);
    try (Table t = UTIL.getConnection().getTable(T)) {
      List<Put> batch = new ArrayList<>();
      for (int r = 0; r < ROWS; r++) {
        byte[] v = new byte[10240];
        rnd.nextBytes(v);
        batch.add(new Put(Bytes.toBytes(String.format("row-%08d", r))).addColumn(F, Bytes.toBytes("q"), v));
        if (batch.size() == 100) {
          t.put(batch);
          batch.clear();
        }
      }
      if (!batch.isEmpty()) {
        t.put(batch);
      }
    }
    try (Table t = UTIL.getConnection().getTable(TW)) {
      byte[] row = Bytes.toBytes(String.format("row-%08d", 0));
      Put p = new Put(row);
      for (int q = 0; q < WIDE; q++) {
        byte[] v = new byte[10240];
        rnd.nextBytes(v);
        if (q == 0) {
          wideQ0Value = v;
        }
        p.addColumn(F, Bytes.toBytes(String.format("q%03d", q)), v);
        if (p.size() == 100) {
          t.put(p);
          p = new Put(row);
        }
      }
      if (!p.isEmpty()) {
        t.put(p);
      }
    }
    for (TableName tn : new TableName[] { T, TW }) {
      HRegion r = UTIL.getMiniHBaseCluster().getRegions(tn).get(0);
      out("LOADED table=" + tn + " rows=" + (tn == T ? ROWS : 1) + " cells=" + (tn == T ? ROWS : WIDE)
        + " regions=" + UTIL.getAdmin().getRegions(tn).size() + " storeFiles="
        + r.getStore(F).getStorefilesCount() + " memstoreDataSize=" + r.getMemStoreDataSize());
    }
    out("LIMIT at=start serverL=" + serverL());
  }

  @AfterAll
  static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
    if (OUT != null) {
      OUT.close();
    }
  }

  private void run(String name, TableName tn, long serverLimit, long clientM, boolean rowFilter,
    long expectCells) throws Exception {
    setServerL(serverLimit);
    long reflected = serverL();
    CALLS.clear();
    Scan scan = new Scan().setCaching(Integer.MAX_VALUE).setMaxResultSize(clientM)
      .setAllowPartialResults(true).setCacheBlocks(false).setScanMetricsEnabled(true);
    if (rowFilter) {
      SingleColumnValueFilter f =
        new SingleColumnValueFilter(F, Bytes.toBytes("q000"), CompareOperator.EQUAL, wideQ0Value);
      f.setFilterIfMissing(true);
      scan.setFilter(f);
    }
    long n = 0;
    ScanMetrics sm;
    Connection conn = UTIL.getConnection();
    try (Table t = conn.getTable(tn); ResultScanner rs = t.getScanner(scan)) {
      for (Result r; (r = rs.next()) != null;) {
        n += r.rawCells().length;
      }
      sm = rs.getScanMetrics();
    }
    long after = serverL();
    out("RUN run=" + name + " table=" + tn + " setL=" + serverLimit + " reflectedL=" + reflected
      + " reflectedAfter=" + after + " clientM=" + clientM + " rowFilter=" + rowFilter + " cells=" + n
      + " expectCells=" + expectCells + " rpcCalls=" + sm.countOfRPCcalls.get() + " bytesInResults="
      + sm.countOfBytesInResults.get());
    List<long[]> calls = new ArrayList<>(CALLS);
    long cum = 0;
    for (int i = 0; i < calls.size(); i++) {
      long[] c = calls.get(i);
      cum += c[2];
      out("CALL run=" + name + " idx=" + i + " of=" + calls.size() + " heap=" + c[0] + " data=" + c[1]
        + " cells=" + c[2] + " cum=" + cum + " results=" + c[3] + " maxCellHeap=" + c[4] + " hasNext=" + c[5]);
    }
    if (n != expectCells) {
      PROBLEMS.add(name + " cells=" + n);
    }
    if (reflected != serverLimit) {
      PROBLEMS.add(name + " reflectedL=" + reflected);
    }
  }

  @Test
  public void testServerKeySweep() throws Exception {
    long big = 1L << 40;
    if (INSTCHECK) {
      run("U1", T, 65536L, big, false, ROWS);
      out("CELLCLASSES " + CLASSES);
      run("U4", T, DEFAULT_L, big, false, ROWS);
      run("U5", T, DEFAULT_L, 65536L, false, ROWS);
      run("U8", TW, 65536L, big, false, WIDE);
      run("U9", TW, 65536L, big, true, WIDE);
    } else {
      run("U1", T, 65536L, big, false, ROWS);
      out("CELLCLASSES " + CLASSES);
      run("U2", T, 1048576L, big, false, ROWS);
      run("U3", T, 8388608L, big, false, ROWS);
      run("U4", T, DEFAULT_L, big, false, ROWS);
      run("U5", T, DEFAULT_L, 65536L, false, ROWS);
      run("U6", T, DEFAULT_L, 1048576L, false, ROWS);
      run("U7", T, DEFAULT_L, 8388608L, false, ROWS);
      run("U8", TW, 65536L, big, false, WIDE);
      run("U9", TW, 65536L, big, true, WIDE);
    }
    rs().getRSRpcServices().onConfigurationChange(rs().getConfiguration());
    out("LIMIT at=end serverL=" + serverL());
    for (TableName tn : new TableName[] { T, TW }) {
      HRegion r = UTIL.getMiniHBaseCluster().getRegions(tn).get(0);
      out("END table=" + tn + " storeFiles=" + r.getStore(F).getStorefilesCount() + " memstoreDataSize="
        + r.getMemStoreDataSize());
    }
    out("PROBLEMS " + PROBLEMS);
    Assertions.assertTrue(PROBLEMS.isEmpty(), PROBLEMS.toString());
  }
}
