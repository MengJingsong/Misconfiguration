/*
 * Stage-4 unit probe, order 69, hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous
 * (B2 as amended A1-A4, 2026-12-10). Not upstream code: lives only in the per-case source copy.
 *
 * As filed (B2a test code), with these amendments:
 *  A1 instrument: live heap is read with the shared measurement library, `python3 jvm.py live-heap <own pid>
 *     --classes OnheapChunk` (jcmd GC.run + GC.run_finalization + GC.class_histogram Total: TLAB-free), run as a
 *     child process; the JSON goes to $S4_OUT/heap-<label>.json. The filed MemoryMXBean reading is kept as
 *     "mxb.*" lines, recorded only.
 *  A2 no Mockito: the HeapMemoryManager is null and the data pool's observer is taken by reflection
 *     (getDataChunksPool), the fallback the file names. A Mockito mock keeps every invocation argument (the pool,
 *     hence the creator and its chunkIdMap) reachable from the mock.
 *  A3 a discarded warm-up arm (8 pre-filled 1 MiB chunks, shrink to 0, clearChunkIds, dropped) runs first in each
 *     test method, and one live-heap call is made before the baseline.
 */
package org.apache.hadoop.hbase.regionserver;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.HeapMemoryTuneObserver;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestChunkPoolShrinkS4 {
  static final int MB = 1024 * 1024;
  static final int N = 256; // initial maxCount: 256 MiB / 1 MiB
  static final String LIB =
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py";
  static final String CHUNK_CLASS = "org.apache.hadoop.hbase.regionserver.OnheapChunk";

  static int targetMb() { // knob: env var, inherited by the forked JVM
    String s = System.getenv("S4_TARGET_MB");
    return s == null ? 64 : Integer.parseInt(s);
  }

  static String outDir() {
    String s = System.getenv("S4_OUT");
    return s == null ? "/tmp" : s;
  }

  static long pid() {
    String n = ManagementFactory.getRuntimeMXBean().getName();
    return Long.parseLong(n.substring(0, n.indexOf('@')));
  }

  /** A1: TLAB-free live heap via measure-lib; also prints the filed MemoryMXBean reading (recorded only). */
  static void liveHeap(String label) throws Exception {
    for (int i = 0; i < 3; i++) {
      System.gc();
      Thread.sleep(300);
    }
    p("mxb." + label + ".usedBytes",
      ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
    String f = outDir() + "/heap-" + label + ".json";
    ProcessBuilder pb = new ProcessBuilder("python3", LIB, "live-heap", Long.toString(pid()),
      "--classes", CHUNK_CLASS + ",java.nio.HeapByteBuffer");
    pb.redirectErrorStream(true);
    pb.redirectOutput(new java.io.File(f));
    int rc = pb.start().waitFor();
    p("heapfile." + label, f + " rc=" + rc);
    String txt = new String(Files.readAllBytes(Paths.get(f)), "UTF-8").replaceAll("\\s+", "");
    p("heapjson." + label, txt);
  }

  static HeapMemoryTuneObserver observerOf(ChunkCreator cc) throws Exception {
    Method m = ChunkCreator.class.getDeclaredMethod("getDataChunksPool"); // A2 (filed fallback)
    m.setAccessible(true);
    return (HeapMemoryTuneObserver) m.invoke(cc);
  }

  static void p(String k, Object v) {
    System.out.println("S4 " + k + "=" + v);
  }

  /** A3: discarded warm-up arm, same code path, small. */
  static void warmUp(String tag) throws Exception {
    ChunkCreator w = new ChunkCreator(MB, false, 8L * MB, 1.0f, 1.0f, null, 0f);
    observerOf(w).onHeapMemoryTune(0L, 0L);
    w.clearChunkIds();
    w = null;
    liveHeap(tag + ".warm");
  }

  /** Main test: pool pre-filled with N idle chunks, then the tuner shrinks it. */
  @Test
  public void idlePoolShrink() throws Exception {
    ChunkCreator.chunkPoolDisabled = false;
    p("T", targetMb());
    warmUp("A");
    liveHeap("A.base");
    // chunkSize 1 MiB, on-heap, global memstore 256 MiB, maxsize 1.0, initialsize 1.0, index% 0
    ChunkCreator cc = new ChunkCreator(MB, false, 256L * MB, 1.0f, 1.0f, null, 0f);
    HeapMemoryTuneObserver pool = observerOf(cc);
    liveHeap("A.before");
    p("before.poolSize", cc.getPoolSize());
    p("before.maxCount", cc.getMaxCount());
    p("before.mapped", cc.numberOfMappedChunks());
    pool.onHeapMemoryTune((long) targetMb() * MB, 0L); // -> L436..L457
    liveHeap("A.after");
    int leaked = 0;
    for (int id = 1; id <= N; id++) {
      if (cc.getChunk(id) != null && !cc.isChunkInPool(id)) {
        leaked++;
      }
    }
    p("after.poolSize", cc.getPoolSize());
    p("after.maxCount", cc.getMaxCount());
    p("after.mapped", cc.numberOfMappedChunks());
    p("after.leaked", leaked);
    cc.clearChunkIds(); // control A: drop the map refs
    liveHeap("A.cleared");
    p("cleared.poolSize", cc.getPoolSize());
    p("cleared.mapped", cc.numberOfMappedChunks());
    p("A.done", 1);
  }

  /** Positive control B: same shrink while all chunks are in use, then returned via putback. */
  @Test
  public void inUseShrinkThenPutback() throws Exception {
    ChunkCreator.chunkPoolDisabled = false;
    p("T", targetMb());
    warmUp("B");
    liveHeap("B.base");
    ChunkCreator cc = new ChunkCreator(MB, false, 256L * MB, 1.0f, 0.0f, null, 0f);
    HeapMemoryTuneObserver pool = observerOf(cc);
    Set<Integer> ids = new HashSet<>();
    List<Chunk> held = new ArrayList<>();
    for (int i = 0; i < N; i++) {
      Chunk c = cc.getChunk();
      held.add(c);
      ids.add(c.getId());
    }
    long fromPool = 0;
    for (Chunk c : held) {
      if (c.isFromPool()) {
        fromPool++;
      }
    }
    liveHeap("B.before");
    p("B.before.fromPool", fromPool);
    p("B.before.mapped", cc.numberOfMappedChunks());
    pool.onHeapMemoryTune((long) targetMb() * MB, 0L); // queue empty: L452 false
    p("B.tuned.maxCount", cc.getMaxCount());
    p("B.tuned.poolSize", cc.getPoolSize());
    held.clear();
    cc.putbackChunks(ids); // L390-L398 keep <= maxCount
    liveHeap("B.after");
    p("B.after.poolSize", cc.getPoolSize());
    p("B.after.mapped", cc.numberOfMappedChunks());
    p("B.done", 1);
  }
}
