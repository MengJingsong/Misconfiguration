/*
 * Stage-4 unit probe, order 72 (hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous).
 * B2a/B2c of the case file, as amended A1-A3 (2026-12-10): the case's test class, with
 *  - one @Test method that runs a discarded warm-up case w0 and then u1..u9 in the filed order (JUnit 5 method order is
 *    not declaration order; one region per case, closed after it);
 *  - every reading of the case kept (T, cell, flushes, distinct pushed sizes, maxActive, activeAfterLoad, activeEnd,
 *    regionDataSize, storeHeap, regionHeap) and, after quiesce, the composition of the memstore (class:cells:dataSize of
 *    each segment from getSegments()) and an in-process live class histogram (DiagnosticCommand gcRun,
 *    gcRunFinalization, gcRun, gcClassHistogram) before the load and after quiesce: instances of
 *    NoTagByteBufferChunkKeyValue (one per MSLAB-copied cell object), CSLMImmutableSegment and ConcurrentSkipListMap$Node.
 * Output: one "IMF-RESULT <label> k=v ..." line per case, to System.out and appended to -Dimf.out (if set).
 * Package org.apache.hadoop.hbase.regionserver for package-private getActive(), getInmemoryFlushSize(),
 * isMemStoreFlushingInMemory(), getSegments() and HStore.memstore.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.CellComparator;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.MemoryCompactionPolicy;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.wal.WAL;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestInMemoryFlushThresholdBound {
  static final byte[] F0 = Bytes.toBytes("info0"), F1 = Bytes.toBytes("info1"), Q = Bytes.toBytes("0");
  static final int VLEN = 1000; // cell = 8 + 44 + 1000 = 1052 bytes
  static final long FLUSH = 268435456L; // region flush size 256 MiB > W
  static final String CELLCLS = "org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue";
  static final String SEGCLS = "org.apache.hadoop.hbase.regionserver.CSLMImmutableSegment";
  static final String NODECLS = "java.util.concurrent.ConcurrentSkipListMap$Node";

  public static class RecordingCMS extends CompactingMemStore {
    final AtomicLong maxActive = new AtomicLong();
    final List<Long> flushed = Collections.synchronizedList(new ArrayList<>());

    public RecordingCMS(Configuration c, CellComparator cmp, HStore s, RegionServicesForStores r,
      MemoryCompactionPolicy p) throws IOException {
      super(c, cmp, s, r, p);
    }

    @Override
    protected boolean checkAndAddToActiveSize(MutableSegment a, Cell cell, MemStoreSizing ms) {
      boolean ok = super.checkAndAddToActiveSize(a, cell, ms);
      maxActive.accumulateAndGet(a.getDataSize(), Math::max); // operand of line 430, after this add
      return ok;
    }

    @Override
    protected void flushInMemory(MutableSegment a) {
      flushed.add(a.getDataSize());
      super.flushInMemory(a);
    }
  }

  static byte[] row(long i) {
    return Bytes.toBytes(String.format("%026d", i)); // 26 bytes, like PE
  }

  static String dcmd(String op) throws Exception {
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    return (String) s.invoke(on, op, new Object[] { new String[0] },
      new String[] { String[].class.getName() });
  }

  /** live instances of CELLCLS, SEGCLS, NODECLS after gcRun + gcRunFinalization + gcRun (histogram forces a full GC too). */
  static long[] live() throws Exception {
    dcmd("gcRun");
    dcmd("gcRunFinalization");
    dcmd("gcRun");
    String text = dcmd("gcClassHistogram");
    long[] r = new long[] { 0, 0, 0, -1 };
    for (String line : text.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length >= 4 && f[0].endsWith(":")) {
        if (f[3].equals(CELLCLS)) r[0] = Long.parseLong(f[1]);
        else if (f[3].equals(SEGCLS)) r[1] = Long.parseLong(f[1]);
        else if (f[3].equals(NODECLS)) r[2] = Long.parseLong(f[1]);
      } else if (f.length >= 3 && f[0].equals("Total")) {
        r[3] = Long.parseLong(f[2]);
      }
    }
    return r;
  }

  static PrintWriter out;

  static synchronized void emit(String s) {
    System.out.println(s);
    if (out != null) {
      out.println(s);
      out.flush();
    }
  }

  void runCase(String label, int n, Double factor, Integer chunk, int cfs, int threads, boolean replay)
    throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.set(HStore.MEMSTORE_CLASS_NAME, RecordingCMS.class.getName());
    conf.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, FLUSH);
    if (factor != null) conf.setDouble(CompactingMemStore.IN_MEMORY_FLUSH_THRESHOLD_FACTOR_KEY, factor);
    if (chunk != null) conf.setInt(MemStoreLAB.CHUNK_SIZE_KEY, chunk);
    HBaseTestingUtility htu = HBaseTestingUtility.createLocalHTU(conf);
    TableDescriptorBuilder tdb = TableDescriptorBuilder.newBuilder(TableName.valueOf("IMF_" + label));
    for (byte[] f : (cfs == 2 ? new byte[][] { F0, F1 } : new byte[][] { F0 })) {
      tdb.setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(f)
        .setInMemoryCompaction(MemoryCompactionPolicy.BASIC).build());
    }
    TableDescriptor td = tdb.build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    WAL wal = HBaseTestingUtility.createWal(conf, htu.getDataTestDir(), ri);
    HRegion region = htu.createLocalHRegion(ri, conf, td, wal);
    HStore store = region.getStore(F0);
    RecordingCMS cms = (RecordingCMS) store.memstore;
    long T = cms.getInmemoryFlushSize();
    byte[] value = new byte[VLEN];
    long[] before = live();
    if (replay) store.startReplayingFromWAL();
    final int nn = n;
    ExecutorService ex = Executors.newFixedThreadPool(threads);
    List<Future<?>> fs = new ArrayList<>();
    long t0 = System.nanoTime();
    for (int t = 0; t < threads; t++) {
      final int tt = t;
      fs.add(ex.submit(() -> {
        for (int i = tt; i < nn; i += threads) {
          Put p = new Put(row(i));
          p.addColumn(F0, Q, value);
          p.setDurability(Durability.SKIP_WAL);
          region.put(p);
        }
        return null;
      }));
    }
    for (Future<?> f : fs) f.get();
    ex.shutdown();
    long loadMs = (System.nanoTime() - t0) / 1000000;
    long activeAfterLoad = cms.getActive().getDataSize();
    if (replay) { // leave replay, then one more put
      store.stopReplayingFromWAL();
      Put p = new Put(row(nn));
      p.addColumn(F0, Q, value);
      p.setDurability(Durability.SKIP_WAL);
      region.put(p);
    }
    while (cms.isMemStoreFlushingInMemory()) Thread.sleep(50); // let in-memory compaction finish
    Thread.sleep(200);
    while (cms.isMemStoreFlushingInMemory()) Thread.sleep(50);
    StringBuilder segs = new StringBuilder();
    long skipCells = 0;
    int cslmSegs = 0;
    for (Segment s : cms.getSegments()) {
      String cn = s.getClass().getSimpleName();
      if (segs.length() > 0) segs.append(',');
      segs.append(cn).append(':').append(s.getCellsCount()).append(':').append(s.getDataSize());
      if (s instanceof MutableSegment || s instanceof CSLMImmutableSegment) skipCells += s.getCellsCount();
      if (s instanceof CSLMImmutableSegment && s.getCellsCount() > 0) cslmSegs++;
    }
    long[] after = live();
    emit("IMF-RESULT " + label + " N=" + nn + " threads=" + threads + " T=" + T + " cell="
      + Segment.getCellLength(new KeyValue(row(0), F0, Q, 1L, value)) + " flushes=" + cms.flushed.size()
      + " flushedSizes(distinct)=" + new TreeSet<>(cms.flushed).toString().replace(" ", "") + " maxActive="
      + cms.maxActive.get() + " activeAfterLoad=" + activeAfterLoad + " activeEnd=" + cms.getActive().getDataSize()
      + " regionDataSize=" + region.getMemStoreDataSize() + " storeHeap=" + cms.heapSize() + " regionHeap="
      + region.getMemStoreHeapSize() + " segs=" + segs + " skipListCells=" + skipCells + " cslmSegs=" + cslmSegs
      + " liveCellsBefore=" + before[0] + " liveCellsAfter=" + after[0] + " liveCslmSegBefore=" + before[1]
      + " liveCslmSegAfter=" + after[1] + " liveNodeBefore=" + before[2] + " liveNodeAfter=" + after[2]
      + " liveTotalBefore=" + before[3] + " liveTotalAfter=" + after[3] + " loadMs=" + loadMs
      + " cms=" + cms.getClass().getSimpleName());
    HBaseTestingUtility.closeRegionAndWAL(region);
    htu.cleanupTestDir();
  }

  void safe(String label, int n, Double factor, Integer chunk, int cfs, int threads, boolean replay) {
    try {
      runCase(label, n, factor, chunk, cfs, threads, replay);
    } catch (Throwable e) {
      emit("IMF-ERROR " + label + " " + e.toString().replace('\n', ' '));
      e.printStackTrace();
    }
  }

  @Test
  public void runAll() throws Exception {
    String o = System.getProperty("imf.out");
    if (o != null && !o.isEmpty()) out = new PrintWriter(new FileWriter(o, true));
    emit("IMF-BEGIN jvm=" + System.getProperty("java.vm.version") + " xmx="
      + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(" ", ""));
    final int N = Integer.getInteger("imf.n", 60000);
    String only = System.getProperty("imf.only", "");
    safe("w0", 6000, 0.02, null, 1, 1, false); // discarded warm-up (A2)
    String[] all = { "u1", "u2", "u3", "u4", "u5", "u6", "u7", "u8", "u9" };
    for (String c : all) {
      if (!only.isEmpty() && !(("," + only + ",").contains("," + c + ","))) continue;
      switch (c) {
        case "u1": safe("u1", N, null, null, 1, 1, false); break;
        case "u2": safe("u2", N, null, 1048576, 1, 1, false); break;
        case "u3": safe("u3", N, 0.005, null, 1, 1, false); break;
        case "u4": safe("u4", N, 0.02, null, 1, 1, false); break;
        case "u5": safe("u5", N, 0.1, null, 1, 1, false); break;
        case "u6": safe("u6", N, 0.5, null, 1, 1, false); break;
        case "u7": safe("u7", N, 0.02, null, 2, 1, false); break;
        case "u8": safe("u8", N, 0.02, null, 1, 8, false); break;
        case "u9": safe("u9", N, 0.02, null, 1, 1, true); break;
        default: break;
      }
    }
    emit("IMF-END");
    if (out != null) out.close();
  }
}
