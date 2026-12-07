package org.apache.hadoop.mapreduce.task.reduce;

import static org.mockito.Mockito.mock;

import java.io.IOException;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

import org.apache.hadoop.fs.LocalFileSystem;
import org.apache.hadoop.io.BoundedByteArrayOutputStream;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapred.JobConf;
import org.apache.hadoop.mapred.MapOutputFile;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.junit.Test;

/** Stage-4 probe (capacity-enforcement-exp, Jingsong order 54): merge.percent trigger vs held memory. */
public class TestMergeThresholdProbe {
  static final int S = 100000;
  static final int N = 200;

  static long getLong(Object o, String name) throws Exception {
    Field f = MergeManagerImpl.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.getLong(o);
  }

  static Thread getThread(Object o, String name) throws Exception {
    Field f = MergeManagerImpl.class.getDeclaredField(name);
    f.setAccessible(true);
    return (Thread) f.get(o);
  }

  static class Reporter implements ExceptionReporter {
    final List<Throwable> ex = new ArrayList<Throwable>();
    public synchronized void reportException(Throwable t) { ex.add(t); t.printStackTrace(System.out); }
  }

  static class ProbeManager extends MergeManagerImpl<Text, Text> {
    ProbeThread probe;
    ProbeManager(JobConf conf, ExceptionReporter r) {
      super(null, conf, mock(LocalFileSystem.class), null, null, null, null,
          null, null, null, null, r, null, mock(MapOutputFile.class));
    }
    @Override
    protected MergeThread<InMemoryMapOutput<Text, Text>, Text, Text> createInMemoryMerger() {
      probe = new ProbeThread(this, getExceptionReporter());
      return probe;
    }
  }

  static class ProbeThread extends MergeThread<InMemoryMapOutput<Text, Text>, Text, Text> {
    volatile String arm = "?";
    volatile float p;
    volatile CountDownLatch latch; // null = FAST
    final List<Long> batches = new ArrayList<Long>();
    ProbeThread(MergeManagerImpl<Text, Text> m, ExceptionReporter r) {
      super(m, Integer.MAX_VALUE, r);
      setDaemon(true);
    }
    @Override
    public void merge(List<InMemoryMapOutput<Text, Text>> inputs) throws IOException {
      long batch = 0;
      for (InMemoryMapOutput<Text, Text> in : inputs) batch += in.getSize();
      long used;
      try { used = getLong(manager, "usedMemory"); } catch (Exception e) { throw new IOException(e); }
      int idx;
      synchronized (batches) { batches.add(batch); idx = batches.size(); }
      System.out.println("MERGE," + arm + "," + p + "," + idx + "," + batch + "," + used);
      CountDownLatch l = latch;
      if (l != null) {
        try { l.await(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); return; }
      }
      for (InMemoryMapOutput<Text, Text> in : inputs) manager.unreserve(in.getSize());
    }
  }

  static void fill(InMemoryMapOutput<Text, Text> out) throws IOException {
    BoundedByteArrayOutputStream st = out.getArrayStream();
    byte[] b = new byte[st.getLimit()];
    st.write(b, 0, b.length);
  }

  static JobConf conf(long total, float p) {
    JobConf c = new JobConf();
    c.setLong(MRJobConfig.REDUCE_MEMORY_TOTAL_BYTES, total);
    c.setFloat(MRJobConfig.SHUFFLE_INPUT_BUFFER_PERCENT, 1.0f);
    c.setFloat(MRJobConfig.SHUFFLE_MEMORY_LIMIT_PERCENT, 0.05f);
    c.setFloat(MRJobConfig.SHUFFLE_MERGE_PERCENT, p);
    return c;
  }

  void runArm(String arm, long total, float p, boolean slow) throws Exception {
    Reporter rep = new Reporter();
    ProbeManager m = new ProbeManager(conf(total, p), rep);
    ProbeThread pt = m.probe;
    pt.arm = arm; pt.p = p;
    CountDownLatch latch = slow ? new CountDownLatch(1) : null;
    pt.latch = latch;
    long L = getLong(m, "memoryLimit"), T = getLong(m, "mergeThreshold"), M = getLong(m, "maxSingleShuffleLimit");
    long peak = 0; int waits = 0; int commits = 0;
    for (int i = 0; i < N; i++) {
      MapOutput<Text, Text> o;
      while (true) {
        o = m.reserve(null, S, 0);
        long u = getLong(m, "usedMemory");
        if (u > peak) peak = u;
        if (o != null) break;
        waits++;
        if (latch != null) latch.countDown();
        m.waitForResource();
      }
      if (!(o instanceof InMemoryMapOutput)) throw new AssertionError("not in-memory: " + o);
      InMemoryMapOutput<Text, Text> mo = (InMemoryMapOutput<Text, Text>) o;
      fill(mo);
      mo.commit();
      commits++;
      if (!slow) m.waitForResource();
    }
    if (latch != null) latch.countDown();
    m.waitForResource();
    long minB = Long.MAX_VALUE, maxB = 0; int merges;
    synchronized (pt.batches) {
      merges = pt.batches.size();
      for (long b : pt.batches) { minB = Math.min(minB, b); maxB = Math.max(maxB, b); }
    }
    if (merges == 0) minB = -1;
    System.out.println("PROBE," + arm + "," + p + "," + L + "," + T + "," + M + "," + merges + ","
        + minB + "," + maxB + "," + peak + "," + waits + "," + commits + ",exceptions=" + rep.ex.size());
    pt.interrupt();
    getThread(m, "onDiskMerger").interrupt();
  }

  @Test(timeout = 120000)
  public void probe() throws Exception {
    System.out.println("JVM," + System.getProperty("java.version") + ",maxMemory=" + Runtime.getRuntime().maxMemory());
    float[] ps = {0.10f, 0.30f, 0.50f, 0.66f, 0.90f, 1.00f};
    for (float p : ps) runArm("FAST", 10000000L, p, false);
    for (float p : ps) runArm("SLOW", 10000000L, p, true);
    runArm("CONTROL", 5000000L, 0.66f, true);
    try {
      new ProbeManager(conf(10000000L, 0.05f), new Reporter());
      System.out.println("INVALID,0.05,no-exception");
    } catch (RuntimeException e) {
      System.out.println("INVALID,0.05,threw," + e.getClass().getName() + "," + e.getMessage());
    }
  }
}
