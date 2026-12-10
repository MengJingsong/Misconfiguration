/*
 * Stage-4 harness, case hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous (order 101).
 * Not upstream. Copied into the per-case source copy at
 * hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowSizeSeekCheck.java
 *
 * Mode from env ROWSIZE_MODE: "instcheck" (V = $ROWSIZE_V or 1 MiB, N = 4 files, small L list; pre-freeze
 * instrument check) or "run" (V = 4 MiB, N = 12 files, the case's L list, B2b).
 * Every reading is one line starting with "ROWSIZE " on stdout and in the file $ROWSIZE_OUT.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CellComparator;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeepDeletedCells;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestRowSizeSeekCheck {

  private static final boolean INST = "instcheck".equals(System.getenv("ROWSIZE_MODE"));
  private static final int V = INST
    ? Integer.parseInt(System.getenv().getOrDefault("ROWSIZE_V", "1048576"))
    : 4 * 1024 * 1024;
  private static final int N = INST ? 4 : 12;
  private static final long[] LS = INST
    ? new long[] { 1L, 2L * V, 1073741824L }
    : new long[] { 1L, 8388608L, 8388808L, 10485760L, 27262976L, 50331648L, 1073741824L };
  /** L of the lazy-seek control (amendment A3): k(L) = 3 in run mode, 2 in instcheck mode. */
  private static final long LAZY_L = INST ? 2L * V : 10485760L;
  private static final int REPS = 5; // measured gets per L (median), after 1 discarded warm-up get
  private static final byte[] ROW = Bytes.toBytes("r1");
  private static final byte[] FAM = Bytes.toBytes("f");

  private static PrintWriter out;

  private static synchronized void emit(String s) {
    String line = "ROWSIZE " + s;
    System.out.println(line);
    try {
      if (out == null) {
        String p = System.getenv("ROWSIZE_OUT");
        out = new PrintWriter(new FileWriter(p == null ? "rowsize-readings.txt" : p, true), true);
      }
      out.println(line);
    } catch (IOException e) {
      System.out.println("ROWSIZE write-error " + e);
    }
  }

  private static byte[] q(int i) {
    return Bytes.toBytes(String.format("q%02d", i));
  }

  /** Part A scanner: counts its own seeks. */
  static final class CountingScanner extends KeyValueScanFixture {
    int seeks;

    CountingScanner(Cell c) {
      super(CellComparator.getInstance(), c);
    }

    @Override
    public boolean seek(Cell key) {
      seeks++;
      return super.seek(key);
    }
  }

  private static String site(Throwable t) {
    for (StackTraceElement e : t.getStackTrace()) {
      if (e.getClassName().equals(StoreScanner.class.getName())) {
        return e.getMethodName();
      }
    }
    return "none";
  }

  private static String oneLine(Throwable t) {
    String m = String.valueOf(t.getMessage()).replace('\n', ' ');
    return m.length() > 160 ? m.substring(0, 160) : m;
  }

  @Test
  public void partA() throws Exception {
    emit("CONFIG part=A V=" + V + " N=" + N + " mode=" + (INST ? "instcheck" : "run"));
    for (long L : LS) {
      Configuration conf = HBaseConfiguration.create();
      conf.setLong(HConstants.TABLE_MAX_ROWSIZE_KEY, L);
      ScanInfo si = new ScanInfo(conf, FAM, 0, Integer.MAX_VALUE, Long.MAX_VALUE,
        KeepDeletedCells.FALSE, HConstants.DEFAULT_BLOCKSIZE, 0, CellComparator.getInstance(),
        false);
      List<CountingScanner> scs = new ArrayList<>();
      for (int i = 0; i < N; i++) {
        scs.add(new CountingScanner(
          new KeyValue(ROW, FAM, q(i), 1L, KeyValue.Type.Put, new byte[V])));
      }
      String ctor = "none";
      String msg = "";
      StoreScanner ss = null;
      try {
        ss = new StoreScanner(new Scan(new Get(ROW)), si, null, scs);
      } catch (Throwable t) {
        ctor = t.getClass().getSimpleName() + "@" + site(t);
        msg = oneLine(t);
      }
      int k = 0;
      long sk = 0, skm1 = 0, delta = -1;
      for (CountingScanner c : scs) {
        if (c.seeks > 0) {
          k++;
          Cell p = c.peek();
          long sz = p == null ? 0 : PrivateCellUtil.estimatedSerializedSizeOf(p);
          if (delta < 0 && p != null) {
            delta = sz - V;
          }
          skm1 = sk;
          sk += sz;
        }
      }
      String seeks = Arrays.toString(scs.stream().mapToInt(c -> c.seeks).toArray()).replace(" ", "");
      // next() outcome: recorded only (amendment A2: store == null in this constructor)
      String nextOut = "not-called";
      if (ss != null) {
        try {
          List<Cell> res = new ArrayList<>();
          int cells = 0;
          boolean more;
          do {
            res.clear();
            more = ss.next(res);
            cells += res.size();
          } while (more);
          nextOut = "OK-cells=" + cells;
        } catch (Throwable t) {
          nextOut = t.getClass().getSimpleName() + "@" + site(t);
        } finally {
          ss.close();
        }
      }
      emit("A L=" + L + " k=" + k + " Sk=" + sk + " Skm1=" + skm1 + " delta=" + delta + " ctor="
        + ctor + " next=" + nextOut + " seeks=" + seeks + " msg=" + msg.replace(' ', '_'));
    }
  }

  private static long fileBytesRead() {
    long s = 0;
    for (FileSystem.Statistics st : FileSystem.getAllStatistics()) {
      if ("file".equals(st.getScheme())) {
        s += st.getBytesRead();
      }
    }
    return s;
  }

  private static long allocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
      .getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  private void partBOne(String arm, long L, boolean lazy, int idx) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HConstants.TABLE_MAX_ROWSIZE_KEY, L);
    HBaseTestingUtility htu = HBaseTestingUtility.createLocalHTU(conf);
    TableName tn = TableName.valueOf("rt" + idx);
    TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(FAM).setBlockCacheEnabled(false)
        .setBloomFilterType(BloomType.NONE).build())
      .build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(tn).build();
    HRegion region =
      HBaseTestingUtility.createRegionAndWAL(ri, htu.getDataTestDir("rowsize-" + idx), conf, td);
    try {
      for (int i = 0; i < N; i++) {
        region.put(new Put(ROW).addColumn(FAM, q(i), new byte[V]));
        region.flush(true);
      }
      int files = region.getStore(FAM).getStorefilesCount();
      long mem = region.getMemStoreDataSize();
      emit("BSETUP arm=" + arm + " L=" + L + " files=" + files + " memstore=" + mem
        + " blockcache=" + (region.getBlockCache() == null ? "null" : "present"));
      for (int rep = 0; rep <= REPS; rep++) {
        Get g = new Get(ROW);
        if (lazy) {
          for (int i = 0; i < N; i++) {
            g.addColumn(FAM, q(i));
          }
        }
        String outcome;
        String st = "none";
        String msg = "";
        int cells = -1;
        long r0 = fileBytesRead();
        long a0 = allocated();
        try {
          Result r = region.get(g);
          cells = r.size();
          outcome = "OK";
        } catch (Throwable t) {
          outcome = t.getClass().getSimpleName();
          st = site(t);
          msg = oneLine(t);
        }
        long a1 = allocated();
        long r1 = fileBytesRead();
        emit("B arm=" + arm + " L=" + L + " rep=" + rep + (rep == 0 ? "(warmup)" : "")
          + " outcome=" + outcome + " site=" + st + " cells=" + cells + " bytesRead=" + (r1 - r0)
          + " alloc=" + (a1 - a0) + " files=" + region.getStore(FAM).getStorefilesCount()
          + " msg=" + msg.replace(' ', '_'));
      }
    } finally {
      HBaseTestingUtility.closeRegionAndWAL(region);
      htu.cleanupTestDir();
    }
  }

  @Test
  public void partB() throws Exception {
    emit("CONFIG part=B V=" + V + " N=" + N + " mode=" + (INST ? "instcheck" : "run") + " Xmx="
      + Runtime.getRuntime().maxMemory() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName());
    int idx = 0;
    for (long L : LS) {
      partBOne("whole", L, false, idx++);
    }
    partBOne("lazy", LAZY_L, true, idx++);
  }
}
