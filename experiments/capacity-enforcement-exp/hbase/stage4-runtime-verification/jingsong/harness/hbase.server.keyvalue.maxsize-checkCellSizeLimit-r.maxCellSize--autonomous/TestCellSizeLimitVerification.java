/*
 * Stage-4 unit probe, order 74, hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous
 * (B2 as amended A1-A4, 2026-12-10). Not upstream code: lives only in the per-case source copy.
 *
 * The as-filed B2e class in JUnit 5 form (HBase 2.6.7 test classes use org.junit.jupiter @Tag), with a fixed table
 * order in one @Test method and the readings also written to the file named by -Dcap.out. One mini cluster
 * (1 master, 1 RegionServer, in-JVM), site hbase.server.keyvalue.maxsize = LMID; one table per arm:
 *   TS (table LSMALL), TM (table LMID), T0 (table 0), TSITE (no table value -> site LMID), TOVER (table LOVER).
 * Per table: puts of V in {L/2, L-32, L-31, L-30, 2L} x N (L = LSMALL for TS, LMID for all others), rows r%04d;
 * per put the outcome, the operand, the region's memstore data size before/after; then a non-atomic batch of
 * 3 x (L-31) + 1 x (L-30) (rows r8000-r8003); for TM two Append steps (rows r9000, r9001); flush; scan.
 * The readings are not asserted (the frozen analyzer judges them); the test fails only on an unexpected error.
 *
 * -Dcap.lsmall / -Dcap.lmid / -Dcap.lover / -Dcap.n let the pre-freeze instcheck use another workload
 * (8192 / 262144 / 1048576, n = 2) so that no reading of the frozen workload exists before the freeze.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Append;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.RetriesExhaustedWithDetailsException;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(RegionServerTests.TAG)
public class TestCellSizeLimitVerification {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final long LSMALL = Long.getLong("cap.lsmall", 65536L);
  static final long LMID = Long.getLong("cap.lmid", 1048576L);
  static final long LOVER = Long.getLong("cap.lover", 4194304L);
  static final int N = Integer.getInteger("cap.n", 5);
  static final String OUT = System.getProperty("cap.out", "");
  static PrintWriter pw;
  static Connection conn;

  static synchronized void out(String s) throws IOException {
    System.out.println(s);
    if (!OUT.isEmpty()) {
      if (pw == null) {
        pw = new PrintWriter(new FileWriter(OUT, true));
      }
      pw.println(s);
      pw.flush();
    }
  }

  static String txt(Throwable e) {
    StringBuilder sb = new StringBuilder();
    for (Throwable t = e; t != null && sb.length() < 2000; t = t.getCause()) {
      sb.append(t.getClass().getSimpleName()).append(": ").append(String.valueOf(t.getMessage())).append(" | ");
    }
    return sb.toString().replace('\n', ' ').replace('\t', ' ');
  }

  @BeforeAll
  public static void setUp() throws Exception {
    UTIL.getConfiguration().setLong(HRegion.HBASE_MAX_CELL_SIZE_KEY, LMID);
    UTIL.startMiniCluster(1);
    Configuration c = new Configuration(UTIL.getConfiguration());
    c.setInt("hbase.client.keyvalue.maxsize", 0); // client pre-check off: every cell reaches the server
    c.setInt("hbase.client.retries.number", 1); // DoNotRetryIOException is never retried
    c.setLong("hbase.client.max.perrequest.heapsize", 64L << 20); // the 4-put batch goes in one request
    c.setLong("hbase.client.max.submit.heapsize", 64L << 20);
    conn = ConnectionFactory.createConnection(c);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    if (conn != null) {
      conn.close();
    }
    UTIL.shutdownMiniCluster();
  }

  private static byte[] row(String s) {
    return Bytes.toBytes(s);
  }

  private void arm(String label, Long tableL, long workL, boolean appendSteps) throws Exception {
    TableName tn = TableName.valueOf(label);
    TableDescriptorBuilder b =
      TableDescriptorBuilder.newBuilder(tn).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F));
    if (tableL != null) {
      b.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, Long.toString(tableL));
    }
    UTIL.getAdmin().createTable(b.build());
    UTIL.waitTableAvailable(tn);
    List<HRegion> regions = UTIL.getHBaseCluster().getRegions(tn);
    HRegion r = regions.get(0);
    out(String.format("TABLE label=%s tableL=%s workL=%d maxCellSize=%d regions=%d", label,
      tableL == null ? "none" : tableL.toString(), workL, r.maxCellSize, regions.size()));
    long lastMem = r.getMemStoreDataSize();
    boolean dropped = false;
    long[] vs = { workL / 2, workL - 32, workL - 31, workL - 30, 2 * workL };
    int i = 0;
    try (Table t = conn.getTable(tn)) {
      for (long v : vs) {
        for (int k = 0; k < N; k++) {
          String rk = String.format("r%04d", i++);
          Put p = new Put(row(rk)).addColumn(F, Q, new byte[(int) v]);
          int operand = PrivateCellUtil.estimatedSerializedSizeOf(p.getFamilyCellMap().get(F).get(0));
          long before = r.getMemStoreDataSize();
          dropped |= before < lastMem;
          String msg = "none";
          int acc = 1;
          try {
            t.put(p);
          } catch (IOException e) {
            acc = 0;
            msg = txt(e);
          }
          long after = r.getMemStoreDataSize();
          dropped |= after < before;
          lastMem = after;
          out(String.format("PUT label=%s row=%s V=%d operand=%d accepted=%d memBefore=%d memDelta=%d msg=%s",
            label, rk, v, operand, acc, before, after - before, msg));
        }
      }
      // non-atomic batch: 3 x (L-31) + 1 x (L-30), one request (client heap limits raised)
      List<Put> batch = new ArrayList<>();
      for (int k = 0; k < 4; k++) {
        long v = k < 3 ? workL - 31 : workL - 30;
        batch.add(new Put(row("r800" + k)).addColumn(F, Q, new byte[(int) v]));
      }
      long before = r.getMemStoreDataSize();
      dropped |= before < lastMem;
      String bmsg = "none";
      int failed = 0;
      StringBuilder failedRows = new StringBuilder();
      try {
        t.put(batch);
      } catch (RetriesExhaustedWithDetailsException e) {
        failed = e.getNumExceptions();
        for (int k = 0; k < e.getNumExceptions(); k++) {
          failedRows.append(Bytes.toString(e.getRow(k).getRow())).append(',');
        }
        bmsg = txt(e.getCause(0));
      } catch (IOException e) {
        failed = -1;
        bmsg = txt(e);
      }
      long after = r.getMemStoreDataSize();
      dropped |= after < before;
      lastMem = after;
      StringBuilder readable = new StringBuilder();
      for (int k = 0; k < 4; k++) {
        Cell c = t.get(new Get(row("r800" + k)).addColumn(F, Q)).getColumnLatestCell(F, Q);
        readable.append(c == null ? -1 : c.getValueLength()).append(',');
      }
      out(String.format(
        "BATCH label=%s workL=%d failed=%d failedRows=%s memDelta=%d readableValueLens=%s msg=%s", label, workL,
        failed, failedRows.length() == 0 ? "-" : failedRows.toString(), after - before, readable, bmsg));
      if (appendSteps) {
        int a600 = (int) (workL * 600 / 1024), a400 = (int) (workL * 400 / 1024); // 614400 / 409600 at 1 MiB
        appendStep(r, t, label, "r9000", a600, a600);
        appendStep(r, t, label, "r9001", a600, a400);
        lastMem = r.getMemStoreDataSize();
      }
      long memPre = r.getMemStoreDataSize();
      UTIL.flush(tn);
      long memPost = r.getMemStoreDataSize();
      int rows = 0;
      long maxV = -1;
      try (ResultScanner rs = t.getScanner(new Scan().addColumn(F, Q))) {
        for (Result res : rs) {
          Cell c = res.getColumnLatestCell(F, Q);
          rows++;
          maxV = Math.max(maxV, c.getValueLength());
          out(String.format("ROW label=%s row=%s valueLen=%d", label, Bytes.toString(res.getRow()),
            c.getValueLength()));
        }
      }
      out(String.format(
        "FLUSH label=%s memBeforeFlush=%d memAfterFlush=%d rows=%d maxValueLen=%d storefiles=%d nfiles=%d"
          + " memDropped=%b",
        label, memPre, memPost, rows, maxV, r.getStore(F).getStorefilesSize(),
        r.getStore(F).getStorefilesCount(), dropped));
    }
  }

  private void appendStep(HRegion r, Table t, String label, String rk, int first, int delta)
    throws IOException {
    long b0 = r.getMemStoreDataSize();
    t.put(new Put(row(rk)).addColumn(F, Q, new byte[first]));
    long b1 = r.getMemStoreDataSize();
    String msg = "none";
    int acc = 1;
    try {
      t.append(new Append(row(rk)).addColumn(F, Q, new byte[delta]).setReturnResults(false));
    } catch (IOException e) {
      acc = 0;
      msg = txt(e);
    }
    long b2 = r.getMemStoreDataSize();
    Cell c = t.get(new Get(row(rk)).addColumn(F, Q)).getColumnLatestCell(F, Q);
    out(String.format(
      "APPEND label=%s row=%s first=%d delta=%d putMemDelta=%d accepted=%d appendMemDelta=%d valueLen=%d msg=%s",
      label, rk, first, delta, b1 - b0, acc, b2 - b1, c == null ? -1 : c.getValueLength(), msg));
  }

  @Test
  public void arms() throws Exception {
    out("JVM args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " java=" + System.getProperty("java.version"));
    out("START lsmall=" + LSMALL + " lmid=" + LMID + " lover=" + LOVER + " n=" + N + " site="
      + UTIL.getConfiguration().get(HRegion.HBASE_MAX_CELL_SIZE_KEY) + " epoch="
      + System.currentTimeMillis() / 1000);
    arm("TS", LSMALL, LSMALL, false);
    arm("TM", LMID, LMID, true);
    arm("T0", 0L, LMID, false);
    arm("TSITE", null, LMID, false);
    arm("TOVER", LOVER, LMID, false);
    out("END epoch=" + System.currentTimeMillis() / 1000);
  }
}
