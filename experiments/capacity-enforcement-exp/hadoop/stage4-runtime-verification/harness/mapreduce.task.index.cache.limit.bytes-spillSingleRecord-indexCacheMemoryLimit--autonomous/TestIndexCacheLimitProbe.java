/*
 * Stage-4 unit tier (B2 + amendments A1-A4 of 2026-11-29) for Jingsong order 45,
 * mapreduce.task.index.cache.limit.bytes / MapTask.spillSingleRecord:1775.
 * Not upstream; copied into the per-case source copy only.
 */
package org.apache.hadoop.mapred;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.Random;
import java.util.concurrent.atomic.AtomicInteger;

import javax.management.ObjectName;

import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.mapred.MapTask.MapOutputBuffer;
import org.apache.hadoop.mapred.Task.TaskReporter;
import org.apache.hadoop.mapreduce.MRConfig;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.apache.hadoop.mapreduce.TaskCounter;
import org.apache.hadoop.mapreduce.TaskType;
import org.apache.hadoop.util.Progress;
import org.apache.log4j.AppenderSkeleton;
import org.apache.log4j.spi.LoggingEvent;
import org.junit.Assert;
import org.junit.Test;

public class TestIndexCacheLimitProbe {

  private static final File ROOT = new File(System.getProperty("idxcap.tmp",
      System.getProperty("test.build.data", "target/test-dir")), "idxcap");

  /** Counts "Record too large for in-memory buffer" INFO lines of MapTask (A2). */
  static final class TooLargeCounter extends AppenderSkeleton {
    final AtomicInteger tooLarge = new AtomicInteger();
    final AtomicInteger finishedSpill = new AtomicInteger();
    final AtomicInteger merging = new AtomicInteger();
    @Override protected void append(LoggingEvent e) {
      String m = String.valueOf(e.getMessage());
      if (m.startsWith("Record too large for in-memory buffer")) tooLarge.incrementAndGet();
      if (m.startsWith("Finished spill")) finishedSpill.incrementAndGet();
      if (m.startsWith("Merging ") && m.endsWith(" sorted segments")) merging.incrementAndGet();
    }
    @Override public void close() { }
    @Override public boolean requiresLayout() { return false; }
  }

  /** Live class histogram of this JVM (forces a full GC): {SpillRecord, HeapByteBuffer} instances. */
  static long[] histo() throws Exception {
    String h = (String) ManagementFactory.getPlatformMBeanServer().invoke(
        new ObjectName("com.sun.management:type=DiagnosticCommand"), "gcClassHistogram",
        new Object[] {new String[0]}, new String[] {String[].class.getName()});
    long sr = 0, hbb = 0, total = 0;
    for (String line : h.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length == 4 && f[3].equals("org.apache.hadoop.mapred.SpillRecord")) sr = Long.parseLong(f[1]);
      if (f.length == 4 && f[3].equals("java.nio.HeapByteBuffer")) hbb = Long.parseLong(f[1]);
      if (f.length == 3 && f[0].equals("Total")) total = Long.parseLong(f[2]);
    }
    return new long[] {sr, hbb, total};
  }

  static Field field(String name) throws Exception {
    Field f = MapOutputBuffer.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
  }

  /** Sum of the real backing-array lengths of the SpillRecords in indexCacheList (A2). */
  static long arrayBytes(MapOutputBuffer<?, ?> mob) throws Exception {
    Field buf = SpillRecord.class.getDeclaredField("buf");
    buf.setAccessible(true);
    long s = 0;
    for (SpillRecord r : mob.indexCacheList) s += ((ByteBuffer) buf.get(r)).array().length;
    return s;
  }

  static long[] indexFiles(File dir) {
    File out = new File(dir, "output");
    long n = 0, bytes = 0;
    File[] fs = out.listFiles();
    if (fs != null) {
      for (File f : fs) {
        if (f.getName().matches("spill\\d+\\.out\\.index")) { n++; bytes += f.length(); }
      }
    }
    return new long[] {n, bytes};
  }

  /**
   * One arm: fresh MapOutputBuffer, n records of key 10 B / value vlen B, partition i % partitions.
   * Prints IDXCAP-REC per record and one IDXCAP summary line.
   */
  void arm(String label, int limit, int partitions, int n, int vlen, float spillPer) throws Exception {
    File dir = new File(ROOT, label);
    FileUtil.fullyDelete(dir);
    Assert.assertTrue(dir.mkdirs());
    long[] base = histo();
    JobConf conf = new JobConf();
    conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
    conf.setNumReduceTasks(partitions);
    conf.setMapOutputKeyClass(BytesWritable.class);
    conf.setMapOutputValueClass(BytesWritable.class);
    conf.setInt(MRJobConfig.IO_SORT_MB, 1);
    conf.setInt(MRJobConfig.INDEX_CACHE_MEMORY_LIMIT, limit);
    conf.setFloat(MRJobConfig.MAP_SORT_SPILL_PERCENT, spillPer);
    MapOutputFile mof = new MROutputFiles();
    mof.setConf(conf);
    TaskAttemptID attemptId = new TaskAttemptID("12345", 1, TaskType.MAP, 1, 1);
    MapTask mockTask = mock(MapTask.class);
    doReturn(mof).when(mockTask).getMapOutputFile();
    doReturn(attemptId).when(mockTask).getTaskID();
    doReturn(new Progress()).when(mockTask).getSortPhase();
    TaskReporter mockReporter = mock(TaskReporter.class);
    doReturn(new Counters.Counter()).when(mockReporter).getCounter(any(TaskCounter.class));
    MapOutputCollector.Context ctx = new MapOutputCollector.Context(mockTask, conf, mockReporter);

    TooLargeCounter cnt = new TooLargeCounter();
    org.apache.log4j.Logger.getLogger(MapTask.class.getName()).addAppender(cnt);
    org.apache.log4j.Logger.getLogger(Merger.class.getName()).addAppender(cnt);

    MapOutputBuffer<BytesWritable, BytesWritable> mob = new MapOutputBuffer<>();
    mob.init(ctx);
    Field fLimit = field("indexCacheMemoryLimit");
    Field fTotal = field("totalIndexCacheMemory");
    Field fParts = field("partitions");
    System.out.println("IDXCAP-INIT," + label + ",limitRead=" + fLimit.getInt(mob)
        + ",partitionsRead=" + fParts.getInt(mob) + ",baseSpillRecord=" + base[0]
        + ",baseHeapByteBuffer=" + base[1]);

    Random rnd = new Random(45L);
    byte[] v = new byte[vlen];
    int maxList = 0, maxTotal = 0;
    long maxFiles = 0;
    boolean perRecord = n <= 1000;
    for (int i = 0; i < n; i++) {
      byte[] k = new byte[10];
      rnd.nextBytes(k);
      mob.collect(new BytesWritable(k), new BytesWritable(v), i % partitions);
      int list = mob.indexCacheList.size();
      int total = fTotal.getInt(mob);
      long[] fl = indexFiles(dir);
      maxList = Math.max(maxList, list);
      maxTotal = Math.max(maxTotal, total);
      maxFiles = Math.max(maxFiles, fl[0]);
      if (perRecord) {
        System.out.println("IDXCAP-REC," + label + "," + i + "," + mob.numSpills + "," + list + ","
            + total + "," + fl[0]);
      }
    }
    long[] pre = histo();
    long preArr = arrayBytes(mob);
    long[] preFiles = indexFiles(dir);
    int preList = mob.indexCacheList.size();
    int preTotal = fTotal.getInt(mob);
    int preSpills = mob.numSpills;   // spills done during collection (sortAndSpill arm: before the final flush spill)

    mob.flush();

    int postList = mob.indexCacheList.size();
    int postTotal = fTotal.getInt(mob);
    long postArr = arrayBytes(mob);
    long[] post = histo();
    long[] postFiles = indexFiles(dir);
    File finalIdx = new File(new File(dir, "output"), "file.out.index");
    File finalOut = new File(new File(dir, "output"), "file.out");
    int spills = mob.numSpills;
    mob.close();
    org.apache.log4j.Logger.getLogger(MapTask.class.getName()).removeAppender(cnt);
    org.apache.log4j.Logger.getLogger(Merger.class.getName()).removeAppender(cnt);

    System.out.println("IDXCAP," + label + ",L=" + limit + ",partitions=" + partitions + ",n=" + n
        + ",vlen=" + vlen + ",numSpills=" + spills + ",preFlushSpills=" + preSpills
        + ",tooLarge=" + cnt.tooLarge.get() + ",finishedSpill=" + cnt.finishedSpill.get()
        + ",mergingLines=" + cnt.merging.get()
        + ",collectMaxList=" + maxList + ",collectMaxTotal=" + maxTotal + ",collectMaxFiles=" + maxFiles
        + ",preList=" + preList + ",preTotal=" + preTotal + ",preArrBytes=" + preArr
        + ",preFiles=" + preFiles[0] + ",preFileBytes=" + preFiles[1]
        + ",preHistoSR=" + (pre[0] - base[0]) + ",preHistoHBB=" + (pre[1] - base[1])
        + ",postList=" + postList + ",postTotal=" + postTotal + ",postArrBytes=" + postArr
        + ",postFiles=" + postFiles[0]
        + ",postHistoSR=" + (post[0] - base[0]) + ",postHistoHBB=" + (post[1] - base[1])
        + ",finalIndexLen=" + finalIdx.length() + ",finalOutLen=" + finalOut.length()
        + ",heapTotalPre=" + pre[2] + ",heapTotalPost=" + post[2]);
    mob = null;
    FileUtil.fullyDelete(dir);
  }

  @Test
  public void probe() throws Exception {
    System.out.println("IDXCAP-JVM,maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc="
        + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName() + ",args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments());
    // B2b arms, fixed order (A2)
    arm("L0", 0, 1000, 60, 1_200_000, 0.8f);
    arm("L100000", 100000, 1000, 60, 1_200_000, 0.8f);
    arm("L1048576", 1048576, 1000, 60, 1_200_000, 0.8f);
    arm("Lmax", Integer.MAX_VALUE, 1000, 60, 1_200_000, 0.8f);
    // B2h second control: default L, partitions 2000
    arm("P2000", 1048576, 2000, 60, 1_200_000, 0.8f);
    // B2h optional: normal sortAndSpill path, 100-byte values, spill.percent 0.05 (A3: informative)
    arm("O", 1048576, 1000, 40000, 100, 0.05f);
  }
}
