/*
 * Stage-4 unit probe, order 77 (hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous).
 * B2 of the case file as amended A1-A5 (2026-12-10). One arm per JVM: -Dfsc.arm=<label> selects it, -Dfsc.out=<file>
 * receives the readings (appended). Arms: u1_2m u1_8m u1_32m u1_control_1g u1_tableAttr_8m_over_32m (U1, MiniHBaseCluster,
 * 1 RS, real MemStoreFlusher) and u2_2m u2_8m u2_32m u2_control_1g (U2, standalone HRegion, recovered-edits replay).
 * Instruments:
 *  - RecordingRegion (installed with hbase.hregion.impl): records the region's memstore heap + off-heap size (the operand
 *    of HRegion.isFlushSize, HRegion.java:5226) at entry of every internalFlushcache(WAL,long,...) call of the measured
 *    table while armed (A2). Pure observation: it calls super unchanged.
 *  - U1: a 1 ms sampler of getMemStoreHeapSize()+getMemStoreOffHeapSize(), and the same value read after every
 *    Table.put(List) returns; store-file count (compaction off) = flush count; getBlockedRequestsCount().
 *  - U2: store-file count and lengths after replayRecoveredEditsIfAny.
 * Output lines: "FSC-RESULT <arm> k=v ...", "FSC-FLUSH <arm> i=<n> heap=<B> off=<B> data=<B> thread=<name> tms=<ms>",
 * "FSC-AFTER <arm> v1,v2,..." (U1 after-put series), "FSC-FILES <arm> len1,len2,..." (U2), "FSC-ERROR <arm> ...".
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.monitoring.MonitoredTask;
import org.apache.hadoop.hbase.monitoring.TaskMonitor;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.apache.hadoop.hbase.wal.WAL;
import org.apache.hadoop.hbase.wal.WALEdit;
import org.apache.hadoop.hbase.wal.WALFactory;
import org.apache.hadoop.hbase.wal.WALKeyImpl;
import org.apache.hadoop.hbase.wal.WALProvider;
import org.apache.hadoop.hbase.wal.WALSplitUtil;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestFlushSizeCap {
  static final byte[] FAM = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");
  static final int VLEN = 1024;
  static final long MIB = 1024L * 1024L;

  /** Observation-only region subclass: records the isFlushSize operand at every flush entry. */
  public static class RecordingRegion extends HRegion {
    static volatile String table = null;
    static volatile boolean armed = false;
    static final long T0 = System.currentTimeMillis();
    static final List<String> FLUSHES = Collections.synchronizedList(new ArrayList<>());

    public RecordingRegion(Path tableDir, WAL wal, FileSystem fs, Configuration confParam,
      RegionInfo regionInfo, TableDescriptor htd, RegionServerServices rsServices) {
      super(tableDir, wal, fs, confParam, regionInfo, htd, rsServices);
    }

    @Override
    protected FlushResultImpl internalFlushcache(WAL wal, long myseqid,
      Collection<HStore> storesToFlush, MonitoredTask status, boolean writeFlushWalMarker,
      FlushLifeCycleTracker tracker) throws IOException {
      if (armed && getRegionInfo().getTable().getNameAsString().equals(table)) {
        FLUSHES.add("heap=" + getMemStoreHeapSize() + " off=" + getMemStoreOffHeapSize() + " data="
          + getMemStoreDataSize() + " seq=" + myseqid + " thread="
          + Thread.currentThread().getName().replace(' ', '_') + " tms="
          + (System.currentTimeMillis() - T0));
      }
      return super.internalFlushcache(wal, myseqid, storesToFlush, status, writeFlushWalMarker,
        tracker);
    }
  }

  static void emit(String line) {
    System.out.println(line);
    String f = System.getProperty("fsc.out");
    if (f != null) {
      try (PrintWriter pw = new PrintWriter(new FileWriter(f, true))) {
        pw.println(line);
      } catch (IOException e) {
        System.out.println("FSC-ERROR cannot write " + f + ": " + e);
      }
    }
  }

  static Configuration baseConf(Configuration c, long f) {
    c.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, f);
    c.setInt(HConstants.HREGION_MEMSTORE_BLOCK_MULTIPLIER, 4);
    c.setClass(HConstants.REGION_IMPL, RecordingRegion.class, HRegion.class);
    return c;
  }

  @Test
  public void run() throws Exception {
    String arm = System.getProperty("fsc.arm", "none");
    emit("FSC-START " + arm + " maxHeap=" + Runtime.getRuntime().maxMemory() + " t="
      + System.currentTimeMillis());
    try {
      switch (arm) {
        case "u1_2m": runU1(arm, 2 * MIB, null, 2 * MIB, 220); break;
        case "u1_8m": runU1(arm, 8 * MIB, null, 8 * MIB, 220); break;
        case "u1_32m": runU1(arm, 32 * MIB, null, 32 * MIB, 220); break;
        case "u1_control_1g": runU1(arm, 1024 * MIB, null, 1024 * MIB, 220); break;
        case "u1_tableAttr_8m_over_32m": runU1(arm, 32 * MIB, 8 * MIB, 8 * MIB, 220); break;
        case "u1_inst_2m": runU1(arm, 2 * MIB, null, 2 * MIB, 40); break;      // pre-freeze instcheck only
        case "u2_2m": runU2(arm, 2 * MIB, 2000); break;
        case "u2_8m": runU2(arm, 8 * MIB, 2000); break;
        case "u2_32m": runU2(arm, 32 * MIB, 2000); break;
        case "u2_control_1g": runU2(arm, 1024 * MIB, 2000); break;
        case "u2_inst_2m": runU2(arm, 2 * MIB, 300); break;                    // pre-freeze instcheck only
        default: emit("FSC-ERROR " + arm + " unknown arm");
      }
    } catch (Throwable t) {
      emit("FSC-ERROR " + arm + " " + t.toString().replace('\n', ' '));
      throw t;
    }
    emit("FSC-END " + arm + " t=" + System.currentTimeMillis());
  }

  void runU1(String arm, long f, Long tableAttr, long expectF, int batches) throws Exception {
    HBaseTestingUtility util = new HBaseTestingUtility();
    baseConf(util.getConfiguration(), f);
    util.startMiniCluster(1);
    try {
      TableName tn = TableName.valueOf("fsc_" + arm);
      TableDescriptorBuilder b = TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of(FAM)).setCompactionEnabled(false)
        .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName());
      if (tableAttr != null) {
        b.setMemStoreFlushSize(tableAttr);
      }
      util.getAdmin().createTable(b.build());
      util.waitTableAvailable(tn);
      List<HRegion> regions = util.getMiniHBaseCluster().getRegions(tn);
      HRegion r = regions.get(0);
      long eff = r.getMemStoreFlushSize();
      emit("FSC-INFO " + arm + " regions=" + regions.size() + " class=" + r.getClass().getSimpleName()
        + " effectiveFlushSize=" + eff + " expected=" + expectF + " confF=" + f + " tableAttr="
        + tableAttr);
      if (eff != expectF) {
        emit("FSC-ERROR " + arm + " effective flush size " + eff + " != " + expectF);
      }
      RecordingRegion.FLUSHES.clear();
      RecordingRegion.table = tn.getNameAsString();
      RecordingRegion.armed = true;
      final AtomicBoolean running = new AtomicBoolean(true);
      final AtomicLong max = new AtomicLong();
      final AtomicLong samples = new AtomicLong();
      Thread sampler = new Thread(() -> {
        while (running.get()) {
          long v = r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
          max.accumulateAndGet(v, Math::max);
          samples.incrementAndGet();
          try {
            Thread.sleep(1);
          } catch (InterruptedException e) {
            return;
          }
        }
      }, "fsc-sampler");
      sampler.setDaemon(true);
      sampler.start();
      Random rnd = new Random(77);
      long[] after = new long[batches];
      long maxAfter = 0;
      long t0 = System.currentTimeMillis();
      try (Table t = util.getConnection().getTable(tn)) {
        for (int i = 0; i < batches; i++) {
          List<Put> ps = new ArrayList<>(1000);
          for (int j = 0; j < 1000; j++) {
            byte[] v = new byte[VLEN];
            rnd.nextBytes(v);
            ps.add(new Put(Bytes.toBytes(String.format("%010d", i * 1000 + j))).addColumn(FAM, Q, v));
          }
          t.put(ps);
          after[i] = r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
          maxAfter = Math.max(maxAfter, after[i]);
        }
      }
      long loadMs = System.currentTimeMillis() - t0;
      // quiesce: no flush requested or running for 3 s (max 120 s)
      long stableSince = System.currentTimeMillis();
      long qStart = stableSince;
      while (System.currentTimeMillis() - stableSince < 3000
        && System.currentTimeMillis() - qStart < 120000) {
        if (r.writestate.flushing || r.writestate.isFlushRequested()) {
          stableSince = System.currentTimeMillis();
        }
        Thread.sleep(50);
      }
      running.set(false);
      sampler.join(5000);
      RecordingRegion.armed = false;
      long residual = r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
      HStore store = r.getStore(FAM);
      List<String> fl = new ArrayList<>(RecordingRegion.FLUSHES);
      emit("FSC-RESULT " + arm + " F=" + expectF + " eff=" + eff + " batches=" + batches
        + " peakSampler=" + max.get() + " samples=" + samples.get() + " peakAfterPut=" + maxAfter
        + " after0=" + after[0] + " storefiles=" + store.getStorefilesCount() + " flushCalls="
        + fl.size() + " blocked=" + r.getBlockedRequestsCount() + " residual=" + residual
        + " residualData=" + r.getMemStoreDataSize() + " flushedCellsSize="
        + store.getFlushedCellsSize() + " flushedCellsCount=" + store.getFlushedCellsCount()
        + " loadMs=" + loadMs + " quiesceTimedOut="
        + (System.currentTimeMillis() - qStart >= 120000));
      for (int i = 0; i < fl.size(); i++) {
        emit("FSC-FLUSH " + arm + " i=" + i + " " + fl.get(i));
      }
      StringBuilder sb = new StringBuilder();
      for (int i = 0; i < batches; i++) {
        sb.append(i == 0 ? "" : ",").append(after[i]);
      }
      emit("FSC-AFTER " + arm + " " + sb);
    } finally {
      RecordingRegion.armed = false;
      util.shutdownMiniCluster();
    }
  }

  void runU2(String arm, long f, int entries) throws Exception {
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration c = baseConf(util.getConfiguration(), f);
    TableName tn = TableName.valueOf("fscr_" + arm);
    TableDescriptor htd = TableDescriptorBuilder.newBuilder(tn)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(FAM)).setCompactionEnabled(false)
      .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(tn).build();
    Path root = util.getDataTestDir("u2-" + arm);
    // A1 (2026-12-10): replayRecoveredEditsIfAny looks for recovered.edits under the conf's root/WAL dir, so the
    // region is created under the conf root dir (hbase.wal.dir unset -> WAL root = root dir).
    CommonFSUtils.setRootDir(c, root);
    HRegion region = HBaseTestingUtility.createRegionAndWAL(ri, root, c, htd);
    WALFactory wals = new WALFactory(c, "u2-" + arm);
    try {
      long eff = region.getMemStoreFlushSize();
      emit("FSC-INFO " + arm + " class=" + region.getClass().getSimpleName() + " effectiveFlushSize="
        + eff + " expected=" + f + " memstoreBefore=" + region.getMemStoreHeapSize());
      Path regiondir = region.getRegionFileSystem().getRegionDir();
      FileSystem fs = region.getRegionFileSystem().getFileSystem();
      Path dir = WALSplitUtil.getRegionDirRecoveredEditsDir(regiondir);
      Path p = new Path(dir, String.format("%019d", 1000));
      fs.create(p).close();
      WALProvider.Writer writer = wals.createRecoveredEditsWriter(fs, p);
      byte[] enc = ri.getEncodedNameAsBytes();
      Random rnd = new Random(77);
      long time = System.currentTimeMillis();
      for (int s = 0; s < entries; s++) {
        WALEdit edit = new WALEdit();
        for (int k = 0; k < 100; k++) {
          byte[] v = new byte[VLEN];
          rnd.nextBytes(v);
          edit.add(new KeyValue(Bytes.toBytes(String.format("%010d", s * 100 + k)), FAM, Q, time,
            KeyValue.Type.Put, v));
        }
        writer.append(new WAL.Entry(
          new WALKeyImpl(enc, tn, 1000L + s, time, HConstants.DEFAULT_CLUSTER_ID), edit));
      }
      writer.close();
      emit("FSC-INFO " + arm + " editsFile=" + p + " len=" + fs.getFileStatus(p).getLen());
      RecordingRegion.FLUSHES.clear();
      RecordingRegion.table = tn.getNameAsString();
      RecordingRegion.armed = true;
      MonitoredTask status = TaskMonitor.get().createStatus(arm);
      Map<byte[], Long> maxSeqIdInStores = new TreeMap<>(Bytes.BYTES_COMPARATOR);
      maxSeqIdInStores.put(FAM, 999L);
      long t0 = System.currentTimeMillis();
      long seq = region.replayRecoveredEditsIfAny(maxSeqIdInStores, null, status);
      long ms = System.currentTimeMillis() - t0;
      RecordingRegion.armed = false;
      HStore store = region.getStore(FAM);
      List<String> fl = new ArrayList<>(RecordingRegion.FLUSHES);
      StringBuilder sb = new StringBuilder();
      for (HStoreFile sf : store.getStorefiles()) {
        sb.append(sb.length() == 0 ? "" : ",").append(fs.getFileStatus(sf.getPath()).getLen());
      }
      emit("FSC-RESULT " + arm + " F=" + f + " eff=" + eff + " entries=" + entries + " seq=" + seq
        + " storefiles=" + store.getStorefilesCount() + " flushCalls=" + fl.size() + " residual="
        + region.getMemStoreHeapSize() + " flushedCellsSize=" + store.getFlushedCellsSize()
        + " flushedCellsCount=" + store.getFlushedCellsCount() + " replayMs=" + ms);
      for (int i = 0; i < fl.size(); i++) {
        emit("FSC-FLUSH " + arm + " i=" + i + " " + fl.get(i));
      }
      emit("FSC-FILES " + arm + " " + sb);
    } finally {
      RecordingRegion.armed = false;
      HBaseTestingUtility.closeRegionAndWAL(region);
      wals.close();
    }
  }
}
