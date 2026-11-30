/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 41:
 * mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous (B2, amendments A1-A5).
 * Not upstream code. Copied into hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/ of a per-run
 * source copy only.
 */
package org.apache.hadoop.mapred;

import java.io.File;
import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.io.DataInputBuffer;
import org.apache.hadoop.io.DataOutputBuffer;
import org.apache.hadoop.mapreduce.MRConfig;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.apache.hadoop.mapreduce.TaskType;
import org.junit.After;
import org.junit.Assert;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TestName;

public class TestBackupStoreCap {

  @Rule public TestName name = new TestName();
  private File dir;

  @Before
  public void setUp() {
    String base = System.getenv("BSCAP_TMP");
    if (base == null) base = System.getProperty("java.io.tmpdir") + "/bscap";
    dir = new File(base, name.getMethodName());
    FileUtil.fullyDelete(dir);
    Assert.assertTrue(dir.mkdirs());
  }

  @After
  public void tearDown() {
    FileUtil.fullyDelete(dir);
  }

  // ---------- reflection helpers ----------
  private static Object get(Object o, String field) throws Exception {
    Class<?> c = o.getClass();
    while (c != null) {
      try {
        Field f = c.getDeclaredField(field);
        f.setAccessible(true);
        return f.get(o);
      } catch (NoSuchFieldException e) {
        c = c.getSuperclass();
      }
    }
    throw new NoSuchFieldException(field);
  }

  private static long liveHeap() {
    System.gc();
    System.gc();
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private static void sizes(File d, long[] out) {
    File[] fs = d.listFiles();
    if (fs == null) return;
    for (File f : fs) {
      if (f.isDirectory()) {
        sizes(f, out);
      } else if (f.getName().matches("backup_.*\\.out")) {
        out[0] += f.length();
        out[2]++;
      } else if (f.getName().matches("\\.backup_.*\\.out\\.crc")) {
        out[1] += f.length();
      }
    }
  }

  private static void instr() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(b.getName()).append('|');
    }
    System.out.println("BSCAP,instr,java=" + System.getProperty("java.version")
        + ",maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc=" + gcs
        + ",args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  /** recLens: value length per record (key length is always 4 raw bytes). */
  private void run(String label, Configuration conf, int[] valueLens, int n) throws Exception {
    instr();
    conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
    TaskAttemptID tid = new TaskAttemptID("cap", 1, TaskType.REDUCE, 0, 0);
    long h0 = liveHeap();
    BackupStore<Object, Object> s = new BackupStore<Object, Object>(conf, tid);
    s.reinitialize();
    Object mc = get(s, "memCache");
    Object ram = get(mc, "ramManager");
    int maxSize = (Integer) get(ram, "maxSize");
    int block0 = (Integer) get(mc, "blockSize");

    byte[] kb = new byte[] {1, 2, 3, 4};
    int maxV = 0;
    for (int v : valueLens) maxV = Math.max(maxV, v);
    byte[] vb = new byte[maxV];
    for (int i = 0; i < vb.length; i++) vb[i] = (byte) i;
    DataInputBuffer k = new DataInputBuffer();
    DataInputBuffer v = new DataInputBuffer();
    for (int i = 0; i < n; i++) {
      k.reset(kb, 4);
      v.reset(vb, valueLens[i % valueLens.length]);
      s.write(k, v);
    }
    int avail1 = (Integer) get(ram, "availableSize");
    long o1write = (long) maxSize - avail1;
    long h1 = liveHeap();

    s.reset();
    int avail2 = (Integer) get(ram, "availableSize");
    long o1reset = (long) maxSize - avail2;

    IdentityHashMap<byte[], Boolean> arrays = new IdentityHashMap<byte[], Boolean>();
    long segUsed = 0;
    int memSegs = 0;
    int diskSegs = 0;
    List<Integer> arrLens = new ArrayList<Integer>();
    for (Merger.Segment<Object, Object> seg : s.segmentList) {
      if (seg.inMemory()) {
        memSegs++;
        segUsed += seg.getLength();
        byte[] b = seg.reader.buffer;
        if (b != null && !arrays.containsKey(b)) {
          arrays.put(b, Boolean.TRUE);
          arrLens.add(b.length);
        }
      } else {
        diskSegs++;
      }
    }
    DataOutputBuffer dout = (DataOutputBuffer) get(mc, "dataOut");
    boolean doutNull = dout == null;
    if (dout != null && !arrays.containsKey(dout.getData())) {
      arrays.put(dout.getData(), Boolean.TRUE);
      arrLens.add(dout.getData().length);
    }
    long o2 = 0;
    for (int len : arrLens) o2 += len;
    // O3 (W1 formula): sum over in-memory segments of (getLength - 18 per segment) / record length
    long o3seg = valueLens.length == 1
        ? (segUsed - 18L * memSegs) / (4 + valueLens[0] + 1
            + org.apache.hadoop.io.WritableUtils.getVIntSize(valueLens[0]))
        : -1;
    long[] disk = new long[3];
    sizes(dir, disk);

    // iterate; count records served from in-memory segments; check value lengths in order
    Field rsi = BackupStore.class.getDeclaredField("readSegmentIndex");
    rsi.setAccessible(true);
    long count = 0, memServed = 0, lenMismatch = 0;
    while (s.hasNext()) {
      int idx = rsi.getInt(s);
      if (s.segmentList.get(idx).inMemory()) memServed++;
      s.next();
      DataInputBuffer val = s.nextValue();
      int vl = val.getLength() - val.getPosition();
      if (vl != valueLens[(int) (count % valueLens.length)]) lenMismatch++;
      count++;
    }

    float p = conf.getFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, 0f);
    long mm = Runtime.getRuntime().maxMemory();
    int expFloat = (int) Math.min(mm * p, Integer.MAX_VALUE);
    int expDouble = (int) Math.min(mm * (double) p, Integer.MAX_VALUE);
    System.out.println("BSCAP," + label + ",maxSize=" + maxSize + ",block0=" + block0
        + ",percent=" + p + ",expFloat=" + expFloat + ",expDouble=" + expDouble
        + ",O1write=" + o1write + ",O1reset=" + o1reset + ",O2=" + o2 + ",O2arrays=" + arrLens.size()
        + ",memSegs=" + memSegs + ",diskSegs=" + diskSegs + ",doutNull=" + doutNull
        + ",O3seg=" + o3seg + ",O3iter=" + memServed + ",diskRecs=" + (count - memServed)
        + ",O4out=" + disk[0] + ",O4crc=" + disk[1] + ",O4files=" + disk[2]
        + ",count=" + count + ",N=" + n + ",lenMismatch=" + lenMismatch
        + ",O6delta=" + (h1 - h0) + ",maxMemory=" + mm
        + ",arrLens=" + summarize(arrLens));
    Assert.assertEquals("iteration count", n, count);
    Assert.assertEquals("value lengths", 0, lenMismatch);
  }

  private static String summarize(List<Integer> l) {
    // run-length encode the array lengths: len x count
    StringBuilder sb = new StringBuilder();
    int i = 0;
    while (i < l.size()) {
      int j = i;
      while (j < l.size() && l.get(j).equals(l.get(i))) j++;
      sb.append(l.get(i)).append('x').append(j - i).append('|');
      i = j;
    }
    return sb.toString();
  }

  private static Configuration sizeConf(int size) {
    Configuration c = new Configuration();
    c.setInt(MRJobConfig.REDUCE_MARKRESET_BUFFER_SIZE, size);
    return c;
  }

  private static Configuration pctConf(float p) {
    Configuration c = new Configuration();
    c.setFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, p);
    return c;
  }

  private static final int[] W1 = new int[] {1000};
  private static final int[] W2 = new int[] {10, 1048560};

  @Test public void k1Size0() throws Exception { run("K1-0-W1", sizeConf(0), W1, 50000); }
  @Test public void k1Size64K() throws Exception { run("K1-65536-W1", sizeConf(65536), W1, 50000); }
  @Test public void k1Size1M() throws Exception { run("K1-1048576-W1", sizeConf(1048576), W1, 50000); }
  @Test public void k1Size4M() throws Exception { run("K1-4194304-W1", sizeConf(4194304), W1, 50000); }
  @Test public void k1Size8M() throws Exception { run("K1-8388608-W1", sizeConf(8388608), W1, 50000); }
  @Test public void k1Size16M() throws Exception { run("K1-16777216-W1", sizeConf(16777216), W1, 50000); }
  @Test public void k1Size64M() throws Exception { run("K1-67108864-W1", sizeConf(67108864), W1, 50000); }
  @Test public void w2Size8M() throws Exception { run("K1-8388608-W2", sizeConf(8388608), W2, 80); }
  @Test public void k2Pct000() throws Exception { run("K2-0.00-W1", pctConf(0.0f), W1, 50000); }
  @Test public void k2Pct001() throws Exception { run("K2-0.01-W1", pctConf(0.01f), W1, 50000); }
  @Test public void k2Pct002() throws Exception { run("K2-0.02-W1", pctConf(0.02f), W1, 50000); }

  @Test
  public void k3Validation() throws Exception {
    TaskAttemptID tid = new TaskAttemptID("cap", 1, TaskType.REDUCE, 0, 0);
    for (float p : new float[] {1.5f, -0.1f}) {
      Configuration c = pctConf(p);
      c.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
      String r;
      try {
        new BackupStore<Object, Object>(c, tid);
        r = "no-exception";
      } catch (IOException e) {
        r = "IOException:" + e.getMessage();
      }
      System.out.println("BSCAP,K3-" + p + ",result=" + r);
      Assert.assertTrue(r.startsWith("IOException"));
    }
  }
}
