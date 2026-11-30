/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 42:
 * mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous (B2, amendments A1-A5).
 * Not upstream code. Copied into hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/ of a
 * per-run source copy only. One BSBUD line per arm; the build label (orig / probe / ablate) comes from env BSBUD_BUILD.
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
import java.util.zip.CRC32;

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

public class TestBackupStoreBudget {

  @Rule public TestName name = new TestName();
  private File dir;
  private static final String BUILD =
      System.getenv("BSBUD_BUILD") == null ? "orig" : System.getenv("BSBUD_BUILD");

  @Before
  public void setUp() {
    String base = System.getenv("BSBUD_TMP");
    if (base == null) base = System.getProperty("java.io.tmpdir") + "/bsbud";
    dir = new File(base, name.getMethodName());
    FileUtil.fullyDelete(dir);
    Assert.assertTrue(dir.mkdirs());
  }

  @After
  public void tearDown() {
    FileUtil.fullyDelete(dir);
  }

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

  /** Line-601 probe counters (present only in the probe build): {reached, true} or {-1, -1}. */
  private static long[] probe() {
    try {
      Class<?> c = Class.forName("org.apache.hadoop.mapred.BackupStore$BackupRamManager");
      Field r = c.getDeclaredField("L601_REACHED");
      Field t = c.getDeclaredField("L601_TRUE");
      r.setAccessible(true);
      t.setAccessible(true);
      return new long[] {r.getLong(null), t.getLong(null)};
    } catch (Exception e) {
      return new long[] {-1, -1};
    }
  }

  private static void instr() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(b.getName()).append('|');
    }
    System.out.println("BSBUD,instr,build=" + BUILD + ",java=" + System.getProperty("java.version")
        + ",maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc=" + gcs
        + ",args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  private static void sizes(File d, long[] out) {
    File[] fs = d.listFiles();
    if (fs == null) return;
    for (File f : fs) {
      if (f.isDirectory()) {
        sizes(f, out);
      } else if (f.getName().matches("backup_.*\\.out")) {
        out[0] += f.length();
        out[1]++;
      }
    }
  }

  /** Distinct byte[] capacities held by in-memory segments plus the open block (dataOut), by identity. */
  private static long retained(BackupStore<Object, Object> s, Object mc, List<Integer> lens, int[] segs)
      throws Exception {
    IdentityHashMap<byte[], Boolean> seen = new IdentityHashMap<byte[], Boolean>();
    long r = 0;
    for (Merger.Segment<Object, Object> seg : s.segmentList) {
      if (seg.inMemory()) {
        segs[0]++;
        byte[] b = seg.reader.buffer;
        if (b != null && !seen.containsKey(b)) {
          seen.put(b, Boolean.TRUE);
          r += b.length;
          if (lens != null) lens.add(b.length);
        }
      } else {
        segs[1]++;
      }
    }
    DataOutputBuffer dout = (DataOutputBuffer) get(mc, "dataOut");
    if (dout != null && !seen.containsKey(dout.getData())) {
      r += dout.getData().length;
      if (lens != null) lens.add(dout.getData().length);
    }
    return r;
  }

  private static byte[] keyBytes(int i, int len) {
    byte[] b = new byte[len];
    for (int j = 0; j < len; j++) b[j] = (byte) ((i >>> (8 * (j % 4))) + j);
    return b;
  }

  /**
   * kl/vl: key and value lengths, cycled over the records.
   */
  private void run(String label, Configuration conf, int[] kl, int[] vl, int n) throws Exception {
    instr();
    conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
    TaskAttemptID tid = new TaskAttemptID("jt", 1, TaskType.REDUCE, 0, 0);
    long[] pr0 = probe();
    BackupStore<Object, Object> s = new BackupStore<Object, Object>(conf, tid);
    s.reinitialize();
    long[] pr1 = probe();
    Object mc = get(s, "memCache");
    Object ram = get(mc, "ramManager");
    int maxSize = (Integer) get(ram, "maxSize");
    int avail0 = (Integer) get(ram, "availableSize");
    int block0 = (Integer) get(mc, "blockSize");
    boolean dout0Null = get(mc, "dataOut") == null;

    int maxV = 0;
    for (int v : vl) maxV = Math.max(maxV, v);
    byte[] vb = new byte[maxV];
    DataInputBuffer k = new DataInputBuffer();
    DataInputBuffer v = new DataInputBuffer();
    CRC32 wcrc = new CRC32();
    long dataBytes = 0;
    for (int i = 0; i < n; i++) {
      int klen = kl[i % kl.length];
      int vlen = vl[i % vl.length];
      byte[] kb = keyBytes(i, klen);
      for (int j = 0; j < vlen; j++) vb[j] = (byte) (i * 31 + j);
      k.reset(kb, klen);
      v.reset(vb, vlen);
      wcrc.update(kb, 0, klen);
      wcrc.update(vb, 0, vlen);
      dataBytes += klen + vlen + org.apache.hadoop.io.WritableUtils.getVIntSize(klen)
          + org.apache.hadoop.io.WritableUtils.getVIntSize(vlen);
      s.write(k, v);
    }
    long[] pr2 = probe();
    int avail1 = (Integer) get(ram, "availableSize");
    int[] segsW = new int[2];
    long rWrite = retained(s, mc, null, segsW);

    s.reset();
    long[] pr3 = probe();
    int avail2 = (Integer) get(ram, "availableSize");
    List<Integer> lens = new ArrayList<Integer>();
    int[] segs = new int[2];
    long r = retained(s, mc, lens, segs);
    long[] disk = new long[2];
    sizes(dir, disk);

    Field rsi = BackupStore.class.getDeclaredField("readSegmentIndex");
    rsi.setAccessible(true);
    long count = 0, memServed = 0, mism = 0;
    CRC32 rcrc = new CRC32();
    while (s.hasNext()) {
      int idx = rsi.getInt(s);
      if (s.segmentList.get(idx).inMemory()) memServed++;
      s.next();
      DataInputBuffer kk = s.nextKey();
      DataInputBuffer vv = s.nextValue();
      int klen = kk.getLength() - kk.getPosition();
      int vlen = vv.getLength() - vv.getPosition();
      if (klen != kl[(int) (count % kl.length)] || vlen != vl[(int) (count % vl.length)]) mism++;
      rcrc.update(kk.getData(), kk.getPosition(), klen);
      rcrc.update(vv.getData(), vv.getPosition(), vlen);
      count++;
    }

    s.reinitialize();
    long[] pr4 = probe();
    int avail4 = (Integer) get(ram, "availableSize");
    int[] segs4 = new int[2];
    long r4closed = 0;
    for (Merger.Segment<Object, Object> seg : s.segmentList) {
      if (seg.inMemory()) r4closed += seg.reader.buffer == null ? 0 : seg.reader.buffer.length;
    }
    int seg4 = s.segmentList.size();

    float p = conf.getFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, 0f);
    long mm = Runtime.getRuntime().maxMemory();
    int expFloat = (int) Math.min(mm * p, Integer.MAX_VALUE);
    System.out.println("BSBUD," + BUILD + "," + label + ",maxSize=" + maxSize + ",percent=" + p
        + ",expFloat=" + expFloat + ",maxMemory=" + mm
        + ",avail0=" + avail0 + ",block0=" + block0 + ",dout0Null=" + dout0Null
        + ",accW=" + ((long) maxSize - avail1) + ",Rw=" + rWrite
        + ",acc=" + ((long) maxSize - avail2) + ",R=" + r + ",arrays=" + lens.size()
        + ",memSegs=" + segs[0] + ",diskSegs=" + segs[1]
        + ",inmem=" + memServed + ",diskRecs=" + (count - memServed)
        + ",fileBytes=" + disk[0] + ",files=" + disk[1]
        + ",count=" + count + ",N=" + n + ",dataBytes=" + dataBytes + ",lenMismatch=" + mism
        + ",crcEqual=" + (wcrc.getValue() == rcrc.getValue())
        + ",avail4=" + avail4 + ",segs4=" + seg4 + ",R4closed=" + r4closed
        + ",p601reach=" + (pr0[0] < 0 ? "na" : (pr2[0] - pr0[0]) + "/" + (pr4[0] - pr0[0]))
        + ",p601true=" + (pr0[0] < 0 ? "na" : (pr1[1] - pr0[1]) + "/" + (pr2[1] - pr0[1]) + "/"
            + (pr4[1] - pr0[1]))
        + ",p601resetDelta=" + (pr0[0] < 0 ? "na" : String.valueOf(pr3[0] - pr2[0]))
        + ",arrLens=" + rle(lens));
    Assert.assertEquals("iteration count", n, count);
    Assert.assertEquals("lengths", 0, mism);
    Assert.assertEquals("crc", wcrc.getValue(), rcrc.getValue());
  }

  private static String rle(List<Integer> l) {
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
    c.setFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, 0.0f);
    if (size > 0) c.setInt(MRJobConfig.REDUCE_MARKRESET_BUFFER_SIZE, size);
    return c;
  }

  private static Configuration pctConf(float p) {
    Configuration c = new Configuration();
    c.setFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, p);
    return c;
  }

  private static final int NU = 335544;
  private static final int[] UK = {8};
  private static final int[] UV = {90};
  private static final int[] AK = {1, 1};
  private static final int[] AV = {1, 1048550};

  @Test public void u0() throws Exception { run("U0", sizeConf(0), UK, UV, NU); }
  @Test public void u1() throws Exception { run("U1", sizeConf(1048576), UK, UV, NU); }
  @Test public void u4() throws Exception { run("U4", sizeConf(4194304), UK, UV, NU); }
  @Test public void u16() throws Exception { run("U16", sizeConf(16777216), UK, UV, NU); }
  @Test public void up() throws Exception { run("UP", pctConf(0.01f), UK, UV, NU); }
  @Test public void ua4() throws Exception { run("UA4", sizeConf(4194304), AK, AV, 80); }
  @Test public void ua16() throws Exception { run("UA16", sizeConf(16777216), AK, AV, 80); }
}
