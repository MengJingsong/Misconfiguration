package org.apache.hadoop.hbase.regionserver;

// Stage-4 probe for hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous (queue order 64).
// The case file's B2a probe, amended before the freeze (A2, 2026-12-08):
//  * heap is read with measure-lib `live-heap` (jcmd GC.class_histogram Total after GC.run + run_finalization,
//    TLAB-free) on this JVM's own pid, not MemoryMXBean after System.gc() (lessons o16/o26);
//  * a discarded warm-up arm (same C, 2000 cells, closed) runs before the baseline (lesson o7), and a
//    discarded first live-heap reading (base0) precedes the baseline "base";
//  * the Configuration is static, so it is live at the baseline and at every later reading;
//  * the measured creator and MSLAB are held in static fields while the "held" reading is taken;
//  * loop mode: the sampling loop survives an OutOfMemoryError in the main thread, and the worker's
//    OutOfMemoryError message is recorded.
// Package org.apache.hadoop.hbase.regionserver for package-private members: ChunkCreator.instance,
// getChunk(int), numberOfMappedChunks(), clearChunkIds(), MemStoreLABImpl.chunks, Chunk.getData(),
// Chunk.getNextFreeOffset().

import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.concurrent.atomic.AtomicReference;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.util.Bytes;

public class MslabChunkProbe {
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final MemoryMXBean MX = ManagementFactory.getMemoryMXBean();
  static final String LIB = System.getProperty("measurelib",
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib");
  static final String CLASSES = "org.apache.hadoop.hbase.regionserver.OnheapChunk,java.nio.HeapByteBuffer,[B";
  static Configuration CONF;
  static ChunkCreator HELD_CC;
  static MemStoreLABImpl HELD_LAB;
  static String OUT, TAG;

  /** KeyValue whose serialized size is exactly len: 20 B infrastructure + 8 B row + 1 + 1 + value. */
  static KeyValue cell(long i, int len) {
    byte[] row = Bytes.toBytes(i);
    KeyValue kv = new KeyValue(row, F, Q, 1L, new byte[len - 30]);
    if (kv.getSerializedSize() != len) throw new IllegalStateException("size " + kv.getSerializedSize());
    return kv;
  }

  static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  /** measure-lib live-heap on this JVM; the JSON goes to OUT/TAG-label.json. */
  static void liveHeap(String label) throws Exception {
    File f = new File(OUT, TAG + "-" + label + ".json");
    ProcessBuilder pb = new ProcessBuilder("python3", LIB + "/jvm.py", "live-heap", pid(), "--classes", CLASSES, "--top", "60");
    pb.redirectOutput(f);
    pb.redirectError(ProcessBuilder.Redirect.INHERIT);
    int rc = pb.start().waitFor();
    System.out.printf("LIVEHEAP label=%s rc=%d file=%s%n", label, rc, f.getName());
  }

  static void fill(MemStoreLABImpl lab, int len, int n) {
    for (int i = 0; i < n; i++) {
      lab.copyCellInto(cell(i, len));
    }
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    final int chunk = Integer.parseInt(a[1]), maxAlloc = Integer.parseInt(a[2]);
    final int len = Integer.parseInt(a[3]), n = Integer.parseInt(a[4]);
    OUT = a.length > 5 ? a[5] : ".";
    TAG = a.length > 6 ? a[6] : mode;
    CONF = HBaseConfiguration.create();
    CONF.setInt(MemStoreLAB.CHUNK_SIZE_KEY, chunk);
    CONF.setInt(MemStoreLAB.MAX_ALLOC_KEY, maxAlloc);
    System.out.printf("START tag=%s mode=%s C=%d maxAlloc=%d len=%d n=%d pid=%s maxHeap=%d%n", TAG, mode, chunk,
      maxAlloc, len, n, pid(), Runtime.getRuntime().maxMemory());

    if (mode.equals("fill")) {
      // discarded warm-up arm: same C and cell size, 2000 cells, closed and dropped
      ChunkCreator.instance = null;
      ChunkCreator.initialize(chunk, false, 1L << 30, 0f, 0f, null, 0.1f);
      MemStoreLABImpl w = new MemStoreLABImpl(CONF);
      fill(w, len, Math.min(n, 2000));
      w.close();
      System.out.printf("WARMUP done mapped=%d%n", ChunkCreator.getInstance().numberOfMappedChunks());
      w = null;
      ChunkCreator.instance = null;
      liveHeap("base0"); // discarded: the first reading after start still holds ~92 KB of one-time int[] (instcheck)
      liveHeap("base");

      ChunkCreator.initialize(chunk, false, 1L << 30, 0f, 0f, null, 0.1f); // pool off: unpooled on-heap
      HELD_CC = ChunkCreator.getInstance();
      HELD_LAB = new MemStoreLABImpl(CONF);
      int copied = 0;
      for (int i = 0; i < n; i++) {
        if (HELD_LAB.copyCellInto(cell(i, len)) != null) copied++;
      }
      long cap = 0, off = 0;
      int overruns = 0;
      for (Integer id : HELD_LAB.chunks) {
        Chunk c = HELD_CC.getChunk(id);
        cap += c.getData().capacity();
        off += c.getNextFreeOffset();
        if (c.getNextFreeOffset() > c.getData().capacity()) overruns++;
      }
      System.out.printf("RESULT fill C=%d maxAlloc=%d len=%d n=%d copied=%d chunks=%d mapped=%d "
        + "sumCapacity=%d sumOffset=%d dataBytes=%d overruns=%d%n", chunk, maxAlloc, len, n, copied,
        HELD_LAB.chunks.size(), HELD_CC.numberOfMappedChunks(), cap, off, (long) n * len, overruns);
      liveHeap("held");
      HELD_LAB.close(); // control: release path (pool off -> chunks leave chunkIdMap)
      System.out.printf("AFTERCLOSE mapped=%d labChunks=%d%n", HELD_CC.numberOfMappedChunks(),
        HELD_LAB.chunks.size());
      liveHeap("closed");
      System.out.println("END fill");
      System.exit(0);
    } else { // "loop"
      ChunkCreator.instance = null;
      ChunkCreator.initialize(chunk, false, 1L << 30, 0f, 0f, null, 0.1f);
      final ChunkCreator cc = ChunkCreator.getInstance();
      final MemStoreLABImpl lab = new MemStoreLABImpl(CONF);
      final AtomicReference<String> out = new AtomicReference<>();
      final String[] msg = new String[1];
      final int[] atEnd = new int[1];
      final Cell theCell = cell(0, len);
      Thread wk = new Thread(() -> {
        try {
          Cell r = lab.copyCellInto(theCell);
          atEnd[0] = cc.numberOfMappedChunks();
          out.set(r == null ? "NULL_BYPASS" : "COPIED");
        } catch (Throwable t) {
          atEnd[0] = cc.numberOfMappedChunks();
          cc.clearChunkIds();
          lab.chunks.clear(); // free heap so main can report
          msg[0] = String.valueOf(t.getMessage());
          out.set(t.getClass().getName());
        }
      }, "probe-worker");
      wk.setDaemon(true);
      long t0 = System.nanoTime();
      wk.start();
      while (out.get() == null && System.nanoTime() - t0 < 30_000_000_000L) {
        try {
          System.out.printf("SAMPLE t_ms=%d mapped=%d heapUsed=%d%n", (System.nanoTime() - t0) / 1_000_000,
            cc.numberOfMappedChunks(), MX.getHeapMemoryUsage().getUsed());
        } catch (Throwable t) {
          // OOME in the sampler itself: skip this sample
        }
        try {
          Thread.sleep(50);
        } catch (Throwable t) {
          // ignore
        }
      }
      long el = (System.nanoTime() - t0) / 1_000_000;
      String o = out.get();
      System.out.printf("RESULT loop C=%d maxAlloc=%d len=%d outcome=%s mappedAtEnd=%d elapsed_ms=%d msg=%s%n", chunk,
        maxAlloc, len, o == null ? "STILL_LOOPING_30s" : o, o == null ? cc.numberOfMappedChunks() : atEnd[0], el,
        msg[0] == null ? "-" : msg[0].replace(' ', '_'));
      System.exit(0);
    }
  }
}
