/*
 * Stage-4 unit probe, order 76, hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous
 * (B2 as amended A1-A3, 2026-12-09). Not upstream code: lives only in the per-case source copy.
 *
 * The as-filed B2e class, ported to JUnit 5 (HBase 2.6.7 test classes use org.junit.jupiter @Tag, not
 * @Category/HBaseClassTestRule), with a fixed arm order in one @Test method and the readings also written to the
 * file named by -Dcap.out. Workload, knob values and observables as filed: a local HRegion per arm
 * (HBaseTestingUtility.createRegionAndWAL), region.append(Append(r, f:q, byte[d])) up to maxAppends times,
 * stopping at the first IOException; then a Get of f:q, the memstore data size, a flush, and the store file size.
 * Calling HRegion.append directly skips RSRpcServices.checkCellSizeLimit, so only HRegion.java:4109 can reject.
 *
 * -Dcap.d (default 1000) and -Dcap.max (default 400) let the pre-freeze instcheck use another workload
 * (d = 3000, max = 40) so that no reading of the frozen workload exists before the freeze.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Append;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestAppendCellSizeCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] R = Bytes.toBytes("r"), F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int D = Integer.getInteger("cap.d", 1000);
  static final int MAX = Integer.getInteger("cap.max", 400);
  static final String OUT = System.getProperty("cap.out", "");
  static PrintWriter pw;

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

  private void run(String label, Long siteLimit, Long tableLimit, int delta, int maxAppends)
    throws IOException {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    if (siteLimit != null) {
      conf.setLong(HRegion.HBASE_MAX_CELL_SIZE_KEY, siteLimit);
    }
    TableDescriptorBuilder b = TableDescriptorBuilder.newBuilder(TableName.valueOf("t_" + label))
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F));
    if (tableLimit != null) {
      b.setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, Long.toString(tableLimit));
    }
    TableDescriptor td = b.build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    HRegion region =
      HBaseTestingUtility.createRegionAndWAL(ri, UTIL.getDataTestDir(label), conf, td);
    try {
      int ok = 0;
      String fail = "none";
      for (int i = 1; i <= maxAppends; i++) {
        try {
          region.append(new Append(R).addColumn(F, Q, new byte[delta]));
          ok++;
        } catch (IOException e) {
          fail = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
          break;
        }
      }
      Cell c = region.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      long mem = region.getMemStoreDataSize();
      region.flush(true);
      long sf = region.getStore(F).getStorefilesSize();
      int nsf = region.getStore(F).getStorefilesCount();
      out(String.format(
        "CAP label=%s d=%d max=%d maxCellSize=%d ok=%d storedSize=%d valueLen=%d memstore=%d storefiles=%d"
          + " nfiles=%d fail=%s",
        label, delta, maxAppends, region.maxCellSize, ok,
        c == null ? 0 : PrivateCellUtil.estimatedSerializedSizeOf(c),
        c == null ? 0 : c.getValueLength(), mem, sf, nsf, fail));
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(region);
    }
  }

  // Scope control (recorded only, A2): HRegion.put is not size-checked in HRegion.
  private void putBypass() throws IOException {
    TableDescriptor td = TableDescriptorBuilder.newBuilder(TableName.valueOf("t_put"))
      .setValue(HRegion.HBASE_MAX_CELL_SIZE_KEY, "65536")
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build();
    HRegion region = HBaseTestingUtility.createRegionAndWAL(
      RegionInfoBuilder.newBuilder(td.getTableName()).build(), UTIL.getDataTestDir("put"),
      UTIL.getConfiguration(), td);
    try {
      String fail = "none";
      try {
        region.put(new Put(R).addColumn(F, Q, new byte[100000]));
      } catch (IOException e) {
        fail = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
      }
      Cell c = region.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      out(String.format("CAP label=put maxCellSize=%d valueLen=%d fail=%s", region.maxCellSize,
        c == null ? 0 : c.getValueLength(), fail));
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(region);
    }
  }

  @Test
  public void arms() throws IOException {
    out("JVM args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " java=" + System.getProperty("java.version"));
    out("START d=" + D + " max=" + MAX + " epoch=" + System.currentTimeMillis() / 1000);
    run("u0", null, 0L, D, MAX);
    run("u1", null, 4096L, D, MAX);
    run("u2", null, 65536L, D, MAX);
    run("u3", null, 262144L, D, MAX);
    run("u4", 65536L, null, D, MAX);
    run("u5", 65536L, 0L, D, MAX);
    run("u6", null, null, D, MAX);
    putBypass();
    out("END epoch=" + System.currentTimeMillis() / 1000);
  }
}
