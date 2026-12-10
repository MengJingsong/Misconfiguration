/*
 * Stage-4 unit probe, order 67, hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous
 * (B2 as amended A1-A4, 2026-12-10). Not upstream code: lives only in the per-case source copy.
 *
 * Drives MemStoreChunkPool through a fresh package-private ChunkCreator per arm (poolSizePercentage = the value
 * HRegionServer passes from hbase.hregion.memstore.chunkpool.maxsize), chunk 256 KiB, global memstore 256 MiB,
 * offheap false, initial 0, no heap manager, index percent 0 (maxCount = p x 1024 exactly).
 *
 * Arms: W (discarded warm-up, p=0.5, n=40); P0000/P0125/P0500/P1000 (p = 0/0.125/0.5/1.0, n = 1536);
 * C200 (p = 1.0, n = 200, below the cap); OOR (p = 1.5, expects IllegalArgumentException);
 * TUNE (p = 1.0, take 1024, lower maxCount to 256 with the pool's own onHeapMemoryTune(64 MiB, 0) while all 1024
 * are in use, then put all back: only the target check ChunkCreator.java:391-393 can hold the queue at 256);
 * NOTUNE (the same without the tune call).
 *
 * Readings ("loaded": the n chunks held; "tuned": TUNE after the tune call; "flushed": after putbackChunks(ids)):
 * maxCount (getMaxCount), created (data pool chunkCount by reflection), fromPool, held, mapped
 * (numberOfMappedChunks), poolSize (getPoolSize = reclaimedChunks.size(), the check's operand), rejected
 * (fromPool - poolSize after put-back = pool chunks the target check sent to removeChunk), and a TLAB-free live
 * class histogram taken in-process (DiagnosticCommand gcRun, gcRunFinalization, gcRun, gcClassHistogram =
 * jcmd GC.class_histogram): live OnheapChunk instances and Total bytes as deltas to the arm's baseline.
 * The chunk list of an arm is local to load(), so only the creator holds chunks after load() returns.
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
  static final int CHUNK = 256 * 1024;
  static final long GLOBAL = 256L * 1024 * 1024;
  static final long TUNED = 64L * 1024 * 1024;
  static final int N = Integer.getInteger("cap.n", 1536);
  static final int NT = Integer.getInteger("cap.nt", 1024);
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

  /** {OnheapChunk instances, Total bytes} of a live histogram after GC + finalization + GC. */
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

  static long created(ChunkCreator cc) throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    return pool == null ? 0 : ((AtomicLong) field(pool, pool.getClass(), "chunkCount")).get();
  }

  static void report(String arm, String stage, float p, int n, ChunkCreator cc, int fromPool, int held,
    long[] base) throws Exception {
    long[] h = liveHisto();
    int poolSize = cc.getPoolSize();
    out(String.format(Locale.ROOT,
      "CAP arm=%s stage=%s p=%.3f n=%d maxCount=%d created=%d fromPool=%d held=%d mapped=%d "
        + "poolSize=%d rejected=%d chunks=%d chunksAbs=%d totalDelta=%d total=%d",
      arm, stage, p, n, cc.getMaxCount(), created(cc), fromPool, held, cc.numberOfMappedChunks(),
      poolSize, stage.equals("flushed") ? fromPool - poolSize : 0, h[0] - base[0], h[0],
      h[1] - base[1], h[1]));
  }

  /** Takes n chunks, holds them for the "loaded" reading, returns {ids, fromPool}. */
  static Object[] load(String arm, float p, ChunkCreator cc, int n, long[] base) throws Exception {
    List<Chunk> held = new ArrayList<>();
    Set<Integer> ids = new HashSet<>();
    int fromPool = 0;
    for (int i = 0; i < n; i++) {
      Chunk c = cc.getChunk();
      held.add(c);
      ids.add(c.getId());
      if (c.isFromPool()) {
        fromPool++;
      }
    }
    report(arm, "loaded", p, n, cc, fromPool, held.size(), base);
    return new Object[] { ids, fromPool };
  }

  static void shutdownPools(ChunkCreator cc) throws Exception {
    for (String nm : new String[] { "dataChunksPool", "indexChunksPool" }) {
      Object pool = field(cc, ChunkCreator.class, nm);
      if (pool != null) {
        ((ScheduledExecutorService) field(pool, pool.getClass(), "scheduleThreadPool"))
          .shutdownNow();
      }
    }
    cc.clearChunksInPool();
    cc.clearChunkIds();
  }

  @SuppressWarnings("unchecked")
  static void arm(String arm, float p, int n, boolean tune) throws Exception {
    long[] base = liveHisto();
    out(String.format(Locale.ROOT, "ARM-BEGIN arm=%s p=%.3f n=%d tune=%b baseChunks=%d baseTotal=%d",
      arm, p, n, tune, base[0], base[1]));
    ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, p, 0.0f, null, 0.0f);
    Object[] r = load(arm, p, cc, n, base);
    Set<Integer> ids = (Set<Integer>) r[0];
    int fromPool = (Integer) r[1];
    if (tune) {
      HeapMemoryManager.HeapMemoryTuneObserver pool =
        (HeapMemoryManager.HeapMemoryTuneObserver) field(cc, ChunkCreator.class, "dataChunksPool");
      pool.onHeapMemoryTune(TUNED, 0L);
      report(arm, "tuned", p, n, cc, fromPool, 0, base);
    }
    cc.putbackChunks(ids);
    ids = null;
    r = null;
    report(arm, "flushed", p, n, cc, fromPool, 0, base);
    shutdownPools(cc);
    out("ARM-END arm=" + arm);
  }

  @Test
  public void capRetainedChunks() throws Exception {
    boolean before = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      out("PROBE-BEGIN n=" + N + " nt=" + NT + " maxHeap=" + Runtime.getRuntime().maxMemory() + " jvm="
        + System.getProperty("java.vm.version") + " args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
      arm("W", 0.5f, 40, false); // discarded warm-up
      arm("P0000", 0.0f, N, false);
      arm("P0125", 0.125f, N, false);
      arm("P0500", 0.5f, N, false);
      arm("P1000", 1.0f, N, false);
      arm("C200", 1.0f, 200, false);
      String oor;
      try {
        ChunkCreator cc = new ChunkCreator(CHUNK, false, GLOBAL, 1.5f, 0.0f, null, 0.0f);
        oor = "none maxCount=" + cc.getMaxCount();
        shutdownPools(cc);
      } catch (Throwable t) {
        oor = t.getClass().getName() + " msg=\"" + t.getMessage() + "\"";
      }
      out("OOR arm=OOR p=1.500 threw=" + oor);
      arm("TUNE", 1.0f, NT, true);
      arm("NOTUNE", 1.0f, NT, false);
      out("PROBE-END");
    } finally {
      ChunkCreator.chunkPoolDisabled = before;
      if (pw != null) {
        pw.close();
      }
    }
  }
}
