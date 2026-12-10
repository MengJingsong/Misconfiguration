package org.apache.hadoop.hbase.regionserver;

// Stage-4 unit probe for hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous
// (queue order 80). It is the case file's B2e test (TestMslabMaxAllocUsage), amended before the freeze (A1-A3,
// 2026-12-10):
//  * one JVM per arm (fresh ChunkCreator singleton, no pool), run as a main from the case copy's test classes;
//  * heap is read with measure-lib `live-heap` (jcmd GC.class_histogram Total after GC.run + run_finalization,
//    TLAB-free) on this JVM's own pid, not MemoryMXBean after System.gc() (lessons o16/o26);
//  * a discarded warm-up arm (same knob, 40 cells, snapshot+clear, dropped) and a discarded first live-heap
//    reading (base0) come before the baseline "base" (lesson o7);
//  * the Configuration, the measured memstore and the sizing are static fields, so they are reachable at every
//    reading (JIT liveness cannot drop them);
//  * optional emulated flush (positive control): after each add, if the accounted heap + off-heap size exceeds
//    FLUSH bytes (the comparison of HRegion.isFlushSize, HRegion.java:5225-5227), the probe runs
//    snapshot() + clearSnapshot() as a flush does after writing the HFile.
// Args: <tag> <knob: int maxAlloc | off> <cells N> <flushBytes, 0 = none> <outDir>
// Package org.apache.hadoop.hbase.regionserver for package-private members: ChunkCreator.instance,
// numberOfMappedChunks(), AbstractMemStore.getActive(), Segment.getMemStoreLAB(), MemStoreLABImpl.chunks.

import java.io.File;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ByteBufferKeyValue;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.InnerStoreCellComparator;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.util.Bytes;

public class MslabMaxAllocProbe {
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");
  static final int VALUE_LEN = 102400;
  static final String LIB = System.getProperty("measurelib",
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib");
  static final String CLASSES = "org.apache.hadoop.hbase.regionserver.OnheapChunk,"
    + "org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue,"
    + "org.apache.hadoop.hbase.KeyValue,org.apache.hadoop.hbase.NoTagsKeyValue,[B";
  static Configuration CONF;
  static DefaultMemStore MS;
  static NonThreadSafeMemStoreSizing SIZING;
  static String OUT, TAG;

  static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  static void liveHeap(String label) throws Exception {
    File f = new File(OUT, TAG + "-" + label + ".json");
    ProcessBuilder pb =
      new ProcessBuilder("python3", LIB + "/jvm.py", "live-heap", pid(), "--classes", CLASSES, "--top", "40");
    pb.redirectOutput(f);
    pb.redirectError(ProcessBuilder.Redirect.INHERIT);
    int rc = pb.start().waitFor();
    System.out.printf("LIVEHEAP label=%s rc=%d file=%s%n", label, rc, f.getName());
  }

  /** The case's B2c cell: row "row%07d" (10 B), f:q, ts 1, 102,400-B value, as a ByteBufferKeyValue (BBE path). */
  static ByteBufferKeyValue cell(int i) {
    KeyValue kv = new KeyValue(Bytes.toBytes(String.format("row%07d", i)), F, Q, 1L, new byte[VALUE_LEN]);
    return new ByteBufferKeyValue(ByteBuffer.wrap(kv.getBuffer()), kv.getOffset(), kv.getLength());
  }

  static int labChunks(DefaultMemStore ms) {
    MemStoreLAB lab = ms.getActive().getMemStoreLAB();
    return lab == null ? -1 : ((MemStoreLABImpl) lab).chunks.size();
  }

  public static void main(String[] a) throws Exception {
    TAG = a[0];
    String knob = a[1];
    int n = Integer.parseInt(a[2]);
    long flush = Long.parseLong(a[3]);
    OUT = a[4];
    CONF = HBaseConfiguration.create();
    if (knob.equals("off")) {
      CONF.setBoolean(MemStoreLAB.USEMSLAB_KEY, false);
    } else {
      CONF.setInt(MemStoreLAB.MAX_ALLOC_KEY, Integer.parseInt(knob));
    }
    System.out.printf("START tag=%s knob=%s n=%d flush=%d pid=%s maxHeap=%d confMaxAlloc=%s mslabEnabled=%s%n",
      TAG, knob, n, flush, pid(), Runtime.getRuntime().maxMemory(), CONF.get(MemStoreLAB.MAX_ALLOC_KEY),
      CONF.get(MemStoreLAB.USEMSLAB_KEY));
    ChunkCreator.instance = null; // fresh singleton, no pool (poolSizePercentage 0 -> ChunkCreator.java:471-474)
    ChunkCreator.initialize(MemStoreLAB.CHUNK_SIZE_DEFAULT, false, 1L << 30, 0f, 0f, null,
      MemStoreLAB.INDEX_CHUNK_SIZE_PERCENTAGE_DEFAULT);
    ChunkCreator cc = ChunkCreator.getInstance();

    // ---- discarded warm-up arm: same knob, 40 cells (2 chunks on the MSLAB route), snapshot + clear, dropped
    DefaultMemStore w;
    try {
      w = new DefaultMemStore(CONF, InnerStoreCellComparator.INNER_STORE_COMPARATOR);
    } catch (Throwable t) {
      Throwable r = t;
      while (r.getCause() != null) r = r.getCause();
      System.out.printf("RESULT tag=%s knob=%s construct=FAILED exc=%s root=%s rootMsg=%s%n", TAG, knob,
        t.getClass().getName(), r.getClass().getName(), String.valueOf(r.getMessage()).replace(' ', '_'));
      System.out.println("END");
      System.exit(0);
      return;
    }
    NonThreadSafeMemStoreSizing ws = new NonThreadSafeMemStoreSizing();
    for (int i = 0; i < Math.min(n, 40); i++) {
      w.add(cell(i), ws);
    }
    MemStoreSnapshot wsnap = w.snapshot();
    w.clearSnapshot(wsnap.getId());
    System.out.printf("WARMUP done cells=%d mapped=%d%n", Math.min(n, 40), cc.numberOfMappedChunks());
    w = null;
    wsnap = null;
    ws = null;
    liveHeap("base0"); // discarded first reading
    liveHeap("base");
    int mapped0 = cc.numberOfMappedChunks();

    // ---- measured fill
    MS = new DefaultMemStore(CONF, InnerStoreCellComparator.INNER_STORE_COMPARATOR);
    SIZING = new NonThreadSafeMemStoreSizing();
    int s = -1, flushes = 0, rejected = 0;
    for (int i = 0; i < n; i++) {
      ByteBufferKeyValue c = cell(i);
      s = c.getSerializedSize();
      try {
        MS.add(c, SIZING);
      } catch (Throwable t) {
        rejected++;
        System.out.printf("REJECT i=%d exc=%s%n", i, t);
      }
      c = null;
      if (flush > 0) {
        MemStoreSize cur = MS.getActive().getMemStoreSize();
        if (cur.getHeapSize() + cur.getOffHeapSize() > flush) {
          MemStoreSnapshot sn = MS.snapshot();
          MS.clearSnapshot(sn.getId());
          flushes++;
        }
      }
    }
    String cellClass = MS.getActive().isEmpty() ? "-" : MS.getActive().last().getClass().getName();
    int lc = labChunks(MS);
    int mappedDelta = cc.numberOfMappedChunks() - mapped0;
    MemStoreSize act = MS.getActive().getMemStoreSize();
    System.out.printf("RESULT tag=%s knob=%s cells=%d S=%d labChunks=%d mappedDelta=%d dataSize=%d heapSizeAcct=%d"
      + " activeDataSize=%d activeHeapSize=%d activeCells=%d flushes=%d rejected=%d cellClass=%s%n", TAG, knob, n, s,
      lc, mappedDelta, SIZING.getMemStoreSize().getDataSize(), SIZING.getMemStoreSize().getHeapSize(),
      act.getDataSize(), act.getHeapSize(), MS.getActive().getCellsCount(), flushes, rejected, cellClass);
    liveHeap("held");

    // ---- release: snapshot + clearSnapshot (what a flush does after writing the HFile); MS stays reachable
    MemStoreSnapshot snap = MS.snapshot();
    MS.clearSnapshot(snap.getId());
    snap = null;
    System.out.printf("AFTERFLUSH mapped=%d mappedDelta=%d activeCells=%d%n", cc.numberOfMappedChunks(),
      cc.numberOfMappedChunks() - mapped0, MS.getActive().getCellsCount());
    liveHeap("flushed");
    System.out.printf("END tag=%s msNull=%s%n", TAG, MS == null);
    System.exit(0);
  }
}
