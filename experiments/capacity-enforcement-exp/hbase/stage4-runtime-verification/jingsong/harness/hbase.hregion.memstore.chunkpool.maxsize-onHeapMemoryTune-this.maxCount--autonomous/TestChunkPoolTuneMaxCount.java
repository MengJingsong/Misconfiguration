/*
 * Stage-4 unit probe, order 68, hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous
 * (B2 as amended A1-A4, 2026-12-10). Not upstream code: lives only in the per-case source copy.
 *
 * Drives MemStoreChunkPool directly through a fresh package-private ChunkCreator per arm (poolSizePercentage = the
 * value HRegionServer passes from hbase.hregion.memstore.chunkpool.maxsize), chunk 256 KiB, global memstore 64 MiB,
 * offheap false, initial 0, no heap manager (the observer is invoked directly, as HeapMemoryManager.java:409-412
 * does), index percent 0 (data pool share = P exactly).
 *
 * Per arm (as filed B2c): U0 init -> U1 load D chunks + putback -> U2 onHeapMemoryTune(128 MiB) (line 444) ->
 * U3 load + putback -> U4 onHeapMemoryTune(32 MiB) (decrease) -> U5a onHeapMemoryTune(128 MiB) (line 444 again) ->
 * U5 load + putback. A discarded warm-up arm (P=0.5, D=40) runs first (lesson of order 7).
 *
 * Every reading: maxCount (getMaxCount), created (data pool chunkCount by reflection: the check's operand),
 * fromPool/held of the load, mapped (chunkIdMap size), poolSize (reclaimedChunks size), and a TLAB-free in-process
 * live class histogram (DiagnosticCommand gcRun, gcRunFinalization, gcRun, gcClassHistogram = jcmd
 * GC.class_histogram): live OnheapChunk instances and Total bytes as deltas to the arm baseline (taken before the
 * arm's ChunkCreator exists). The chunk list of a load is local to load(); only ids leave it.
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
public class TestChunkPoolTuneMaxCount {
  static final int CHUNK = 256 * 1024;
  static final long MIB = 1024L * 1024;
  static final long GLOBAL = 64 * MIB;
  static final long UP = 128 * MIB;
  static final long DOWN = 32 * MIB;
  static final int D = Integer.getInteger("cap.d", 400);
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
      "CAP arm=%s stage=%s p=%.2f D=%d maxCount=%d created=%d fromPool=%d held=%d mapped=%d "
        + "poolSize=%d chunks=%d chunksAbs=%d totalDelta=%d total=%d",
      arm, stage, p, D, cc.getMaxCount(), created(cc), fromPool, held, cc.numberOfMappedChunks(),
      cc.getPoolSize(), h[0] - base[0], h[0], h[3] - base[3], h[3]));
  }

  /** Takes d chunks and holds them for the "loaded" reading; returns their ids only. */
  static Set<Integer> load(String arm, String stage, float p, ChunkCreator cc, int d, long[] base)
    throws Exception {
    List<Chunk> held = new ArrayList<>();
    Set<Integer> ids = new HashSet<>();
    int fromPool = 0;
    for (int i = 0; i < d; i++) {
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

  static void cycle(String arm, String tag, float p, ChunkCreator cc, int d, long[] base)
    throws Exception {
    Set<Integer> ids = load(arm, tag + "-loaded", p, cc, d, base);
    cc.putbackChunks(ids);
    ids = null;
    report(arm, tag + "-flushed", p, cc, 0, 0, base);
  }

  static void tune(String arm, String tag, float p, ChunkCreator cc, long memstore, long[] base)
    throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    if (pool != null) { // P = 0: no pool, nothing registered (as in the RS, ChunkCreator.java:492-495)
      ((HeapMemoryManager.HeapMemoryTuneObserver) pool).onHeapMemoryTune(memstore, 0L);
    }
    report(arm, tag, p, cc, 0, 0, base);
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

  static void arm(String arm, float p, int d) throws Exception {
    long[] base = liveHisto();
    out(String.format(Locale.ROOT, "ARM-BEGIN arm=%s p=%.2f D=%d baseChunks=%d baseTotal=%d", arm, p,
      d, base[0], base[3]));
    ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, p, 0.0f, null, 0.0f);
    report(arm, "U0-init", p, cc, 0, 0, base);
    cycle(arm, "U1", p, cc, d, base);
    tune(arm, "U2-tuneUp", p, cc, UP, base);
    cycle(arm, "U3", p, cc, d, base);
    tune(arm, "U4-tuneDown", p, cc, DOWN, base);
    tune(arm, "U5a-tuneUpAgain", p, cc, UP, base);
    cycle(arm, "U5", p, cc, d, base);
    shutdownPools(cc);
    out("ARM-END arm=" + arm);
  }

  @Test
  public void tuneMaxCount() throws Exception {
    boolean before = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      out("PROBE-BEGIN D=" + D + " maxHeap=" + Runtime.getRuntime().maxMemory() + " jvm="
        + System.getProperty("java.vm.version") + " args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
      arm("W", 0.5f, 40); // discarded warm-up
      arm("P000", 0.0f, D);
      arm("P025", 0.25f, D);
      arm("P050", 0.5f, D);
      arm("P100", 1.0f, D);
      out("PROBE-END");
    } finally {
      ChunkCreator.chunkPoolDisabled = before;
      if (pw != null) {
        pw.close();
      }
    }
  }
}
