/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
 * Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous, unit tier B2 as amended A1-A3.
 * The case file's B2e test, with A2's changes: JUnit 5 (HBase 2.6.7 tests), readings written to
 * target/mrs-readings.txt with the call's position in the scan, the server ceiling read back by reflection
 * around U5, and every arm run before any check (the only in-test assertion, 512 cells per arm, is recorded
 * and checked at the end, so one miss does not stop the sweep). Bands are checked by check-unit.py.
 * Not upstream code. Copied into hbase-server/src/test/java/org/apache/hadoop/hbase/client/ of a per-case copy.
 */
package org.apache.hadoop.hbase.client;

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
import org.apache.hadoop.hbase.client.metrics.ScanMetrics;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.regionserver.HRegionServer;
import org.apache.hadoop.hbase.regionserver.InternalScanner;
import org.apache.hadoop.hbase.regionserver.RSRpcServices;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ClientTests.TAG)
@Tag(MediumTests.TAG)
public class TestScanMaxResultSizeCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName T = TableName.valueOf("mrs");
  private static final byte[] F = Bytes.toBytes("f");
  static final List<long[]> CALLS = Collections.synchronizedList(new ArrayList<>());
  static final List<String> CLASSES = Collections.synchronizedList(new ArrayList<>());
  static PrintWriter OUT;
  static final List<String> PROBLEMS = new ArrayList<>();

  static void out(String s) {
    System.out.println("MRS " + s);
    OUT.println(s);
    OUT.flush();
  }

  /** Records, per postScannerNext (one per scan RPC), heap = sum cell.heapSize(), data, cells. */
  public static final class SizeRecorder implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public boolean postScannerNext(ObserverContext<RegionCoprocessorEnvironment> c,
      InternalScanner s, List<Result> results, int limit, boolean hasNext) {
      long heap = 0, data = 0, cells = 0, maxCell = 0;
      for (Result r : results) {
        for (Cell cell : r.rawCells()) {
          heap += cell.heapSize();
          data += PrivateCellUtil.estimatedSerializedSizeOf(cell);
          maxCell = Math.max(maxCell, cell.heapSize());
          cells++;
          if (CLASSES.size() < 3) {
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

  static long serverCeiling(HRegionServer rs) throws Exception {
    Field f = RSRpcServices.class.getDeclaredField("maxScannerResultSize");
    f.setAccessible(true);
    return f.getLong(rs.getRSRpcServices());
  }

  @BeforeAll
  static void setUp() throws Exception {
    new File("target").mkdirs();
    OUT = new PrintWriter(new FileWriter("target/mrs-readings.txt", false));
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV maxMemory=" + Runtime.getRuntime().maxMemory() + " gcs=" + gcs + " java="
      + System.getProperty("java.version") + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    UTIL.startMiniCluster(1);
    Configuration c = UTIL.getConfiguration();
    out("CONF serverMax=" + c.getLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, -1)
      + " clientMax=" + c.get(HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY) + " caching="
      + c.get(HConstants.HBASE_CLIENT_SCANNER_CACHING) + " preadMaxBytes="
      + c.get("hbase.storescanner.pread.max.bytes") + " usePread="
      + c.get("hbase.storescanner.use.pread") + " quota=" + c.get("hbase.quota.enabled"));
    TableDescriptor td = TableDescriptorBuilder.newBuilder(T)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
      .setCoprocessor(SizeRecorder.class.getName()).build();
    UTIL.getAdmin().createTable(td);
    Random rnd = new Random(1);
    try (Table t = UTIL.getConnection().getTable(T)) {
      for (int r = 0; r < 32; r++) {
        Put p = new Put(Bytes.toBytes(String.format("row-%05d", r)));
        for (int q = 0; q < 16; q++) {
          byte[] v = new byte[65536];
          rnd.nextBytes(v);
          p.addColumn(F, Bytes.toBytes(String.format("q%02d", q)), v);
        }
        t.put(p);
      }
    }
    UTIL.getAdmin().flush(T);
    out("LOADED rows=32 cellsPerRow=16 valueBytes=65536 regions="
      + UTIL.getAdmin().getRegions(T).size() + " blocksize="
      + UTIL.getAdmin().getDescriptor(T).getColumnFamily(F).getBlocksize() + " serverCeiling="
      + serverCeiling(UTIL.getMiniHBaseCluster().getRegionServer(0)));
  }

  @AfterAll
  static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
    if (OUT != null) {
      OUT.close();
    }
  }

  private void run(String name, Connection conn, long m, boolean rowFilter) throws Exception {
    CALLS.clear();
    Scan scan = new Scan().setAllowPartialResults(true).setCacheBlocks(false);
    scan.setScanMetricsEnabled(true);
    if (m > 0) {
      scan.setMaxResultSize(m);
    }
    if (rowFilter) {
      scan.setFilter(new SingleColumnValueFilter(F, Bytes.toBytes("q00"),
        CompareOperator.NOT_EQUAL, Bytes.toBytes("never")));
    }
    long n = 0;
    long effM;
    ScanMetrics sm;
    try (Table t = conn.getTable(T); ResultScanner rs = t.getScanner(scan)) {
      effM = ((ClientScanner) rs).getMaxResultSize();
      for (Result r; (r = rs.next()) != null;) {
        n += r.rawCells().length;
      }
      sm = rs.getScanMetrics();
    }
    out("RUN run=" + name + " setM=" + m + " clientM=" + effM + " rowFilter=" + rowFilter
      + " cells=" + n + " rpcCalls=" + sm.countOfRPCcalls.get() + " bytesInResults="
      + sm.countOfBytesInResults.get());
    long maxHeap = 0, sumHeap = 0;
    List<long[]> calls = new ArrayList<>(CALLS);
    for (int i = 0; i < calls.size(); i++) {
      long[] c = calls.get(i);
      out("CALL run=" + name + " idx=" + i + " of=" + calls.size() + " heap=" + c[0] + " data="
        + c[1] + " cells=" + c[2] + " results=" + c[3] + " maxCellHeap=" + c[4] + " hasNext="
        + c[5]);
      maxHeap = Math.max(maxHeap, c[0]);
      sumHeap += c[0];
    }
    out("SUMMARY run=" + name + " calls=" + calls.size() + " maxHeap=" + maxHeap + " sumHeap="
      + sumHeap + " cells=" + n);
    if (n != 512) {
      PROBLEMS.add(name + " cells=" + n);
    }
  }

  @Test
  public void testSweep() throws Exception {
    Connection c = UTIL.getConnection();
    run("U1", c, 256L << 10, false);
    out("CELLCLASSES " + CLASSES);
    run("U2", c, 1L << 20, false);
    run("U3", c, 4L << 20, false);
    Configuration cc = new Configuration(UTIL.getConfiguration());
    cc.setLong(HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY, 512L << 10);
    try (Connection c2 = ConnectionFactory.createConnection(cc)) {
      run("U4", c2, -1, false);
    }
    HRegionServer rs = UTIL.getMiniHBaseCluster().getRegionServer(0);
    Configuration sc = new Configuration(rs.getConfiguration());
    sc.setLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, 512L << 10);
    out("U5 serverCeiling before=" + serverCeiling(rs));
    rs.getRSRpcServices().onConfigurationChange(sc);
    out("U5 serverCeiling during=" + serverCeiling(rs));
    try {
      run("U5", c, 4L << 20, false);
    } finally {
      rs.getRSRpcServices().onConfigurationChange(rs.getConfiguration());
      out("U5 serverCeiling after=" + serverCeiling(rs));
    }
    run("U6", c, 256L << 10, true);
    out("PROBLEMS " + PROBLEMS);
    Assertions.assertTrue(PROBLEMS.isEmpty(), PROBLEMS.toString());
  }
}
