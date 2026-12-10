/*
 * Stage-4 unit probe, order 66, hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous
 * (B2 as amended A1-A4, 2026-12-09). Not upstream code: lives only in the per-case source copy.
 *
 * The case file's B2e test, with its knobs unchanged (chunk 1 MiB, global memstore G = 64 MiB, initial 0, no heap
 * manager, index percent 0, N = 100 chunks per round, p = 0.0/0.25/0.5/1.0 -> maxCount 0/16/32/64) and two test
 * methods (directPoolCap, mslabPathCap). Amended (A2): the heap instrument is a TLAB-free live class histogram taken
 * in-process (DiagnosticCommand gcRun, gcRunFinalization, gcRun, gcClassHistogram = jcmd GC.class_histogram): live
 * OnheapChunk instances and the Total bytes, as deltas to the arm's baseline (taken before the arm's ChunkCreator
 * exists); a discarded warm-up arm (p=0.5, 10 chunks, one round) runs first; the chunk list of a round is local to
 * load(), so nothing but the creator holds a chunk after load() returns; each arm's pool statistics executors are
 * shut down and its maps cleared at the end of the arm.
 *
 * Instruments: maxCount (getMaxCount), created (data pool chunkCount, the check's operand, by reflection), fromPool
 * (chunks of the round with isFromPool()), mapped (numberOfMappedChunks = chunkIdMap size), poolSize
 * (reclaimedChunks.size()), live OnheapChunk count and Total bytes.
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
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
@TestMethodOrder(MethodOrderer.MethodName.class)
public class TestChunkPoolMaxCountCap {
  static final int CHUNK = 1 << 20; // 1 MiB
  static final long G = 64L << 20; // 64 MiB global memstore size
  static final int N = Integer.getInteger("cap.n", 100); // chunks demanded per round
  static final String OUT = System.getProperty("cap.out", "");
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

  // ---- live histogram, in-process jcmd GC.class_histogram (after GC.run + GC.run_finalization + GC.run) ----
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

  /** The check's operand: the data pool's chunkCount (ChunkCreator.java:326, 368). 0 without a pool. */
  static long created(ChunkCreator cc) throws Exception {
    Object pool = field(cc, ChunkCreator.class, "dataChunksPool");
    return pool == null ? 0 : ((AtomicLong) field(pool, pool.getClass(), "chunkCount")).get();
  }

  static void report(String arm, String stage, float p, ChunkCreator cc, int fromPool, int held,
    long[] base) throws Exception {
    long[] h = liveHisto();
    out(String.format(Locale.ROOT,
      "CAP arm=%s stage=%s p=%.2f N=%d maxCount=%d created=%d fromPool=%d held=%d mapped=%d "
        + "poolSize=%d chunks=%d chunksAbs=%d totalDelta=%d total=%d",
      arm, stage, p, N, cc.getMaxCount(), created(cc), fromPool, held, cc.numberOfMappedChunks(),
      cc.getPoolSize(), h[0] - base[0], h[0], h[3] - base[3], h[3]));
  }

  /** Takes k chunks, holds them for the "loaded" reading, returns their ids (the chunks stay local). */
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

  static void arm(String arm, float p, int k, int rounds) throws Exception {
    long[] base = liveHisto();
    out(String.format(Locale.ROOT, "ARM-BEGIN arm=%s p=%.2f N=%d baseChunks=%d baseTotal=%d", arm, p,
      k, base[0], base[3]));
    ChunkCreator cc = new ChunkCreator(CHUNK, false, G, p, 0f, null, 0f);
    for (int r = 1; r <= rounds; r++) {
      Set<Integer> ids = load(arm, "loaded-r" + r, p, cc, k, base);
      cc.putbackChunks(ids);
      ids = null;
      report(arm, "flushed-r" + r, p, cc, 0, 0, base);
    }
    shutdownPools(cc);
    out("ARM-END arm=" + arm);
  }

  @Test
  public void directPoolCap() throws Exception {
    boolean saved = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      out("PROBE-BEGIN test=directPoolCap N=" + N + " maxHeap=" + Runtime.getRuntime().maxMemory()
        + " jvm=" + System.getProperty("java.vm.version") + " args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
      arm("W", 0.5f, 10, 1); // discarded warm-up (A2)
      arm("P000", 0.0f, N, 2);
      arm("P025", 0.25f, N, 2);
      arm("P050", 0.5f, N, 2);
      arm("P100", 1.0f, N, 2);
      out("PROBE-END test=directPoolCap");
    } finally {
      ChunkCreator.chunkPoolDisabled = saved;
    }
  }

  /** The real MSLAB path: N MemStoreLABImpl instances each copy one 100-byte-value KeyValue, then close. */
  @Test
  public void mslabPathCap() throws Exception {
    ChunkCreator savedInstance = ChunkCreator.instance;
    boolean savedDisabled = ChunkCreator.chunkPoolDisabled;
    ChunkCreator.chunkPoolDisabled = false;
    try {
      long[] base = liveHisto();
      out(String.format(Locale.ROOT, "ARM-BEGIN arm=MSLAB p=0.25 N=%d baseChunks=%d baseTotal=%d", N,
        base[0], base[3]));
      ChunkCreator c = new ChunkCreator(CHUNK, false, G, 0.25f, 0f, null, 0f); // maxCount 16
      ChunkCreator.instance = c; // MemStoreLABImpl uses ChunkCreator.getInstance()
      Configuration conf = new Configuration();
      conf.setInt(MemStoreLAB.CHUNK_SIZE_KEY, CHUNK);
      KeyValue kv =
        new KeyValue(Bytes.toBytes("r"), Bytes.toBytes("f"), Bytes.toBytes("q"), new byte[100]);
      List<MemStoreLABImpl> labs = new ArrayList<>();
      int nullCopies = 0;
      for (int i = 0; i < N; i++) {
        MemStoreLABImpl lab = new MemStoreLABImpl(conf);
        if (lab.copyCellInto(kv) == null) {
          nullCopies++;
        }
        labs.add(lab);
      }
      long[] h1 = liveHisto();
      out(String.format(Locale.ROOT,
        "MSLAB stage=live maxCount=%d created=%d mapped=%d poolSize=%d labs=%d nullCopies=%d chunks=%d "
          + "totalDelta=%d",
        c.getMaxCount(), created(c), c.numberOfMappedChunks(), c.getPoolSize(), labs.size(), nullCopies,
        h1[0] - base[0], h1[3] - base[3]));
      for (MemStoreLABImpl lab : labs) {
        lab.close();
      }
      labs.clear();
      labs = null;
      long[] h2 = liveHisto();
      out(String.format(Locale.ROOT,
        "MSLAB stage=closed maxCount=%d created=%d mapped=%d poolSize=%d chunks=%d totalDelta=%d",
        c.getMaxCount(), created(c), c.numberOfMappedChunks(), c.getPoolSize(), h2[0] - base[0],
        h2[3] - base[3]));
      shutdownPools(c);
      out("ARM-END arm=MSLAB");
    } finally {
      ChunkCreator.instance = savedInstance;
      ChunkCreator.chunkPoolDisabled = savedDisabled;
      if (pw != null) {
        pw.flush();
      }
    }
  }
}
