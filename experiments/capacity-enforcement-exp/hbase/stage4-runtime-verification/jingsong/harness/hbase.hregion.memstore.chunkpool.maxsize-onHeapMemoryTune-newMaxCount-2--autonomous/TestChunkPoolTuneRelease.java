/*
 * Stage-4 unit probe, order 70, hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous
 * (B2 as amended A1-A4, 2026-12-10). Not upstream code: lives only in the per-case source copy.
 *
 * The case file's B2a test (TestChunkPoolTuneRelease), same knobs: chunk 2 MiB, global memstore G = 400 MiB,
 * poolSizePercentage 1.0, initial count 1.0, index percent 0 -> 200 pre-allocated data chunks (ids 1..200, FIFO);
 * newMemstoreSize M = 400/300/200/100/0 MiB passed to the data pool's onHeapMemoryTune (newMaxCount
 * k = 200/150/100/50/0); the clearChunkIds() control; the in-use variant (50 drawn, M = 100 MiB, put back).
 * Amended (A2): one @Test running the arms in a fixed order after a discarded warm-up arm; no Mockito (the observer is
 * the data pool itself, read by reflection from ChunkCreator.dataChunksPool and called as HeapMemoryTuneObserver;
 * the heap manager argument is null, so no mock keeps invocation arguments reachable); heap read TLAB-free as an
 * in-process live class histogram (DiagnosticCommand gcRun, gcRunFinalization, gcRun, gcClassHistogram): live
 * OnheapChunk instances and Total bytes, as deltas to the arm's baseline taken before the arm's ChunkCreator exists;
 * WeakReference counts are read right after such a histogram (two full GCs); no asserts (the frozen analyze_unit.py
 * judges the TUNE/INUSE lines); each arm's statistics executor is shut down and its maps cleared at the end.
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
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
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.HeapMemoryTuneObserver;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolTuneRelease {
  static final long MIB = 1024L * 1024L;
  static final int CHUNK = (int) (2 * MIB); // default chunk size
  static final String OUT = System.getProperty("tune.out", "");
  static final String CHUNK_CLASS = "org.apache.hadoop.hbase.regionserver.OnheapChunk";

  static PrintWriter pw;

  static synchronized void out(String s) throws Exception {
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

  /** {OnheapChunk instances, Total bytes} of the live heap after GC + finalization + GC. */
  static long[] liveHisto() throws Exception {
    dcmd("gcRun");
    dcmd("gcRunFinalization");
    dcmd("gcRun");
    String text = dcmd("gcClassHistogram");
    long cN = 0, totB = -1;
    for (String line : text.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length == 4 && f[0].endsWith(":") && f[3].equals(CHUNK_CLASS)) {
        cN = Long.parseLong(f[1]);
      } else if (f.length == 3 && f[0].equals("Total")) {
        totB = Long.parseLong(f[2]);
      }
    }
    if (totB < 0) {
      throw new IllegalStateException("histogram without Total line");
    }
    return new long[] { cN, totB };
  }

  static Object field(Object o, Class<?> c, String n) throws Exception {
    Field f = c.getDeclaredField(n);
    f.setAccessible(true);
    return f.get(o);
  }

  static HeapMemoryTuneObserver dataPool(ChunkCreator cc) throws Exception {
    return (HeapMemoryTuneObserver) field(cc, ChunkCreator.class, "dataChunksPool");
  }

  static long created(ChunkCreator cc) throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    return pool == null ? 0 : ((AtomicLong) field(pool, pool.getClass(), "chunkCount")).get();
  }

  static List<WeakReference<Chunk>> refs(ChunkCreator cc, int from, int to) {
    List<WeakReference<Chunk>> l = new ArrayList<>();
    for (int id = from; id <= to; id++) {
      Chunk c = cc.getChunk(id);
      l.add(new WeakReference<>(c)); // a null chunk gives a cleared reference (counted as not alive)
    }
    return l;
  }

  static int alive(List<WeakReference<Chunk>> l) {
    int n = 0;
    for (WeakReference<Chunk> r : l) {
      if (r.get() != null) {
        n++;
      }
    }
    return n;
  }

  static int trimmedButMapped(ChunkCreator cc, int n) {
    int t = 0;
    for (int id = 1; id <= n; id++) {
      if (cc.getChunk(id) != null && !cc.isChunkInPool(id)) {
        t++;
      }
    }
    return t;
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

  /** One tune arm: fresh creator with G (pool full), tune to M, then the clearChunkIds() control. */
  static void tuneArm(String arm, long g, long m) throws Exception {
    long[] base = liveHisto();
    ChunkCreator cc = new ChunkCreator(CHUNK, false, g, 1.0f, 1.0f, null, 0f);
    int n = cc.getMaxCount();
    List<WeakReference<Chunk>> all = refs(cc, 1, n);
    long[] h0 = liveHisto();
    int a0 = alive(all);
    out(String.format(Locale.ROOT,
      "TUNE arm=%s stage=S0 G_MiB=%d M_MiB=%d maxCount=%d created=%d poolSize=%d mapped=%d alive=%d "
        + "chunks=%d totalDelta=%d baseTotal=%d",
      arm, g / MIB, m / MIB, cc.getMaxCount(), created(cc), cc.getPoolSize(),
      cc.numberOfMappedChunks(), a0, h0[0] - base[0], h0[1] - base[1], base[1]));
    dataPool(cc).onHeapMemoryTune(m, 0L); // -> the loop at ChunkCreator.java:454
    int maxCount = cc.getMaxCount();
    int poolSize = cc.getPoolSize();
    int mapped = cc.numberOfMappedChunks();
    int tbm = trimmedButMapped(cc, n);
    long[] h1 = liveHisto();
    int a1 = alive(all);
    out(String.format(Locale.ROOT,
      "TUNE arm=%s stage=S1 G_MiB=%d M_MiB=%d maxCount=%d created=%d poolSize=%d mapped=%d "
        + "trimmedButMapped=%d alive=%d chunks=%d totalDelta=%d",
      arm, g / MIB, m / MIB, maxCount, created(cc), poolSize, mapped, tbm, a1, h1[0] - base[0],
      h1[1] - base[1]));
    cc.clearChunkIds(); // control: drop the map's references only (the queue keeps its chunks)
    long[] h2 = liveHisto();
    int a2 = alive(all);
    out(String.format(Locale.ROOT,
      "TUNE arm=%s stage=CTL G_MiB=%d M_MiB=%d maxCount=%d poolSize=%d mapped=%d alive=%d chunks=%d "
        + "totalDelta=%d",
      arm, g / MIB, m / MIB, cc.getMaxCount(), cc.getPoolSize(), cc.numberOfMappedChunks(), a2,
      h2[0] - base[0], h2[1] - base[1]));
    shutdownPools(cc);
    out("ARM-END arm=" + arm);
  }

  /** Same decrease, 50 chunks in use at tune time and put back afterwards (both release paths). */
  static void inUseArm() throws Exception {
    long[] base = liveHisto();
    ChunkCreator cc = new ChunkCreator(CHUNK, false, 400 * MIB, 1.0f, 1.0f, null, 0f);
    Set<Integer> drawn = draw(cc, 50); // FIFO: ids 1..50
    List<WeakReference<Chunk>> inUse = refs(cc, 1, 50);
    List<WeakReference<Chunk>> trimmed = refs(cc, 51, 150);
    List<WeakReference<Chunk>> kept = refs(cc, 151, 200);
    dataPool(cc).onHeapMemoryTune(100 * MIB, 0L); // newMaxCount 50: polls ids 51..150
    int poolAfterTune = cc.getPoolSize();
    cc.putbackChunks(drawn); // toAdd = 50 - 50 = 0 -> removeChunk (ChunkCreator.java:397)
    drawn = null;
    long[] h = liveHisto();
    out(String.format(Locale.ROOT,
      "INUSE maxCount=%d created=%d poolAfterTune=%d poolAfterPutback=%d mapped=%d aliveInUse=%d "
        + "aliveTrimmed=%d aliveKept=%d chunks=%d totalDelta=%d",
      cc.getMaxCount(), created(cc), poolAfterTune, cc.getPoolSize(), cc.numberOfMappedChunks(),
      alive(inUse), alive(trimmed), alive(kept), h[0] - base[0], h[1] - base[1]));
    shutdownPools(cc);
    out("ARM-END arm=INUSE");
  }

  /** Draws k chunks; the chunk objects stay local to this method, only their ids are returned. */
  static Set<Integer> draw(ChunkCreator cc, int k) {
    Set<Integer> ids = new HashSet<>();
    for (int i = 0; i < k; i++) {
      ids.add(cc.getChunk().getId());
    }
    return ids;
  }

  @Test
  public void tuneRelease() throws Exception {
    boolean saved = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      out("PROBE-BEGIN maxHeap=" + Runtime.getRuntime().maxMemory() + " jvm="
        + System.getProperty("java.vm.version") + " args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
      tuneArm("W", 20 * MIB, 10 * MIB); // discarded warm-up (A2): 10 chunks, tuned to 5
      tuneArm("M400", 400 * MIB, 400 * MIB);
      tuneArm("M300", 400 * MIB, 300 * MIB);
      tuneArm("M200", 400 * MIB, 200 * MIB);
      tuneArm("M100", 400 * MIB, 100 * MIB);
      tuneArm("M000", 400 * MIB, 0L);
      inUseArm();
      out("PROBE-END");
    } finally {
      ChunkCreator.chunkPoolDisabled = saved;
      if (pw != null) {
        pw.flush();
      }
    }
  }
}
