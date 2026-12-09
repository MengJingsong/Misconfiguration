/*
 * Stage-4 unit probe, order 65, hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous
 * (B2 as amended A1-A4, 2026-12-08). Not upstream code: lives only in the per-case source copy.
 *
 * Drives MemStoreChunkPool directly through a fresh package-private ChunkCreator per arm (the value HRegionServer
 * passes from hbase.hregion.memstore.chunkpool.maxsize is the poolSizePercentage argument), chunk 1 MiB, global
 * memstore 128 MiB, offheap false, initial 0, no heap manager, index percent 0.1.
 *
 * Per arm: baseline live histogram (no ChunkCreator yet) -> 2 rounds of {take K chunks and hold them, reading
 * "loaded"; drop them and putbackChunks(ids), reading "flushed"}. A discarded warm-up arm (p=0.5, K=20, one round)
 * runs first (lesson of order 7). After the p=1.0 arm's rounds a tuner-decrease probe (recorded only).
 *
 * Instruments: maxCount (getMaxCount), created (data pool chunkCount, the check's operand, by reflection),
 * fromPool (chunks of the round with isFromPool()), mapped (numberOfMappedChunks = chunkIdMap size), poolSize
 * (reclaimedChunks.size()), and a TLAB-free live class histogram taken in-process (DiagnosticCommand gcRun,
 * gcRunFinalization, gcClassHistogram = jcmd GC.class_histogram): live OnheapChunk instances and the Total bytes,
 * both as deltas to the arm's baseline. The chunk list of a round is local to load(), so nothing but the pool
 * holds a chunk after load() returns.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolMaxSizeCap {
  static final int CHUNK = 1024 * 1024;
  static final long GLOBAL = 128L * 1024 * 1024;
  static final int K = Integer.getInteger("cap.k", 200);
  static final String OUT = System.getProperty("cap.out", "");
  static final String CHUNK_CLASS = "org.apache.hadoop.hbase.regionserver.OnheapChunk";

  static PrintWriter pw;

  static void out(String s) throws Exception {
    System.out.println(s);
    if (!OUT.isEmpty()) {
      if (pw == null) {
        pw = new PrintWriter(new FileWriter(OUT, true));
      }
      pw.println(s);
      pw.flush();
    }
  }

  // ---- live histogram, in-process jcmd GC.class_histogram (after GC.run + GC.run_finalization) ----
  static String dcmd(String op) throws Exception {
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    return (String) s.invoke(on, op, new Object[] { new String[0] },
      new String[] { String[].class.getName() });
  }

  /** returns {OnheapChunk instances, OnheapChunk bytes, Total instances, Total bytes} */
  static long[] liveHisto() throws Exception {
    dcmd("gcRun");
    dcmd("gcRunFinalization");
    dcmd("gcRun");
    String text = dcmd("gcClassHistogram");
    long cN = 0, cB = 0, totN = -1, totB = -1;
    for (String line : text.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length == 4 && f[0].endsWith(":") && f[3].equals(CHUNK_CLASS)) {
        cN = Long.parseLong(f[1]);
        cB = Long.parseLong(f[2]);
      } else if (f.length == 3 && f[0].equals("Total")) {
        totN = Long.parseLong(f[1]);
        totB = Long.parseLong(f[2]);
      }
    }
    if (totB < 0) {
      throw new IllegalStateException("histogram without Total line");
    }
    return new long[] { cN, cB, totN, totB };
  }

  static Object field(Object o, Class<?> c, String n) throws Exception {
    Field f = c.getDeclaredField(n);
    f.setAccessible(true);
    return f.get(o);
  }

  static long created(ChunkCreator cc) throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    return pool == null ? 0 : ((AtomicLong) field(pool, pool.getClass(), "chunkCount")).get();
  }

  static void report(String arm, String stage, float p, ChunkCreator cc, int fromPool, int held,
    long[] base) throws Exception {
    long[] h = liveHisto();
    out(String.format(Locale.ROOT,
      "CAP arm=%s stage=%s p=%.2f K=%d maxCount=%d created=%d fromPool=%d held=%d mapped=%d "
        + "poolSize=%d chunks=%d chunksAbs=%d totalDelta=%d total=%d",
      arm, stage, p, K, cc.getMaxCount(), created(cc), fromPool, held, cc.numberOfMappedChunks(),
      cc.getPoolSize(), h[0] - base[0], h[0], h[3] - base[3], h[3]));
  }

  /** Takes k chunks, holds them for the "loaded" reading, returns their ids. */
  static Set<Integer> load(String arm, String stage, float p, ChunkCreator cc, int k, long[] base)
    throws Exception {
    List<Chunk> held = new ArrayList<>();
    Set<Integer> ids = new HashSet<>();
    int fromPool = 0;
    for (int i = 0; i < k; i++) {
      Chunk c = cc.getChunk();
      held.add(c);
      ids.add(c.getId());
      if (c.isFromPool()) {
        fromPool++;
      }
    }
    report(arm, stage, p, cc, fromPool, held.size(), base);
    return ids;
  }

  static void shutdownPools(ChunkCreator cc) throws Exception {
    for (String n : new String[] { "dataChunksPool", "indexChunksPool" }) {
      Object pool = field(cc, ChunkCreator.class, n);
      if (pool != null) {
        ((ScheduledExecutorService) field(pool, pool.getClass(), "scheduleThreadPool"))
          .shutdownNow();
      }
    }
    cc.clearChunksInPool();
    cc.clearChunkIds();
  }

  static void arm(String arm, float p, int k, int rounds, boolean tune) throws Exception {
    long[] base = liveHisto();
    out(String.format(Locale.ROOT, "ARM-BEGIN arm=%s p=%.2f K=%d baseChunks=%d baseTotal=%d", arm, p,
      k, base[0], base[3]));
    ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, p, 0.0f, null, 0.1f);
    for (int r = 1; r <= rounds; r++) {
      Set<Integer> ids = load(arm, "loaded-r" + r, p, cc, k, base);
      cc.putbackChunks(ids);
      ids = null;
      report(arm, "flushed-r" + r, p, cc, 0, 0, base);
    }
    if (tune) {
      HeapMemoryManager.HeapMemoryTuneObserver pool =
        (HeapMemoryManager.HeapMemoryTuneObserver) field(cc, ChunkCreator.class, "dataChunksPool");
      pool.onHeapMemoryTune(GLOBAL / 2, 0);
      long[] h = liveHisto();
      out(String.format(Locale.ROOT,
        "TUNE arm=%s p=%.2f maxCount=%d created=%d mapped=%d poolSize=%d chunks=%d totalDelta=%d", arm,
        p, cc.getMaxCount(), created(cc), cc.numberOfMappedChunks(), cc.getPoolSize(), h[0] - base[0],
        h[3] - base[3]));
    }
    shutdownPools(cc);
    out("ARM-END arm=" + arm);
  }

  @Test
  public void capRetainedChunks() throws Exception {
    boolean before = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      out("PROBE-BEGIN K=" + K + " maxHeap=" + Runtime.getRuntime().maxMemory() + " jvm="
        + System.getProperty("java.vm.version") + " args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
      arm("W", 0.5f, 20, 1, false); // discarded warm-up
      arm("P00", 0.0f, K, 2, false);
      arm("P01", 0.1f, K, 2, false);
      arm("P05", 0.5f, K, 2, false);
      arm("P10", 1.0f, K, 2, true);
      out("PROBE-END");
    } finally {
      ChunkCreator.chunkPoolDisabled = before;
      if (pw != null) {
        pw.close();
      }
    }
  }
}
