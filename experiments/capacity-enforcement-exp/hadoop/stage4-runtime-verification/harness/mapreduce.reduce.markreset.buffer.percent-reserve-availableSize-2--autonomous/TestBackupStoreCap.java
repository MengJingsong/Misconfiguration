/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 43:
 * mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous (B2, amendments A1-A5).
 * Check under test: BackupStore.java:611 `if (availableSize < minSize)` in BackupRamManager.reserve(int, int).
 * Not upstream code. Copied into hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/ of a per-run
 * source copy only.
 */
package org.apache.hadoop.mapred;

import java.io.File;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.IdentityHashMap;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.io.DataInputBuffer;
import org.apache.hadoop.io.WritableUtils;
import org.apache.hadoop.mapreduce.MRConfig;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.apache.hadoop.mapreduce.TaskType;
import org.apache.log4j.Appender;
import org.apache.log4j.AppenderSkeleton;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.apache.log4j.spi.Filter;
import org.apache.log4j.spi.LoggingEvent;
import org.junit.Assert;
import org.junit.Test;

public class TestBackupStoreCap {

  private static final String BS_LOGGER = BackupStore.class.getName();

  /** Captures BackupStore DEBUG lines of interest (line 612 "No space available", reserve/unreserve counts). */
  static class Capture extends AppenderSkeleton {
    final List<String> noSpace = new ArrayList<String>();
    long reserving, unreserving, memBlock;
    void clear() { noSpace.clear(); reserving = unreserving = memBlock = 0; }
    @Override protected void append(LoggingEvent e) {
      String m = String.valueOf(e.getMessage());
      if (m.startsWith("No space available")) noSpace.add(m.replace(',', ';'));
      else if (m.startsWith("Reserving:")) reserving++;
      else if (m.startsWith("Unreserving:")) unreserving++;
      else if (m.startsWith("Created a new mem block")) memBlock++;
    }
    @Override public void close() { }
    @Override public boolean requiresLayout() { return false; }
  }

  private static final Capture CAP = new Capture();

  /** BackupStore DEBUG on, but kept out of the console (per-record "WRITE TO MEM/DISK" lines would flood it). */
  private static void installCapture() {
    Logger bs = Logger.getLogger(BS_LOGGER);
    bs.setLevel(Level.DEBUG);
    bs.addAppender(CAP);
    Enumeration<?> apps = Logger.getRootLogger().getAllAppenders();
    while (apps.hasMoreElements()) {
      ((Appender) apps.nextElement()).addFilter(new Filter() {
        @Override public int decide(LoggingEvent e) {
          return (BS_LOGGER.equals(e.getLoggerName()) && e.getLevel() == Level.DEBUG) ? DENY : NEUTRAL;
        }
      });
    }
  }

  private static Field field(Class<?> c0, String name) throws Exception {
    Class<?> c = c0;
    while (c != null) {
      try {
        Field f = c.getDeclaredField(name);
        f.setAccessible(true);
        return f;
      } catch (NoSuchFieldException e) {
        c = c.getSuperclass();
      }
    }
    throw new NoSuchFieldException(name);
  }

  private static Object get(Object o, String name) throws Exception {
    return field(o.getClass(), name).get(o);
  }

  /** usedAfterGc(): three System.gc() calls, then the MemoryMXBean heap used figure (B2a). */
  private static long usedAfterGc() {
    System.gc(); System.gc(); System.gc();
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
        out[1]++;
      }
    }
  }

  private static void instr() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) gcs.append(b.getName()).append('|');
    System.out.println("BSCAP,instr,java=" + System.getProperty("java.version")
        + ",maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc=" + gcs
        + ",args=" + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(',', ';'));
  }

  private final List<String> failures = new ArrayList<String>();

  /** One knob x shape arm (B2a test core, with amendment A2 additions). */
  @SuppressWarnings("unchecked")
  private void run(String label, int sizeBytes, float percent, int keyLen, int valLen, int n) throws Exception {
    String base = System.getenv("BSCAP_TMP");
    if (base == null) base = System.getProperty("test.build.data", "target/test-dir");
    File dir = new File(base, "bscap-" + label);
    FileUtil.fullyDelete(dir);
    dir.mkdirs();
    Configuration conf = new Configuration();
    if (sizeBytes > 0) conf.setInt(MRJobConfig.REDUCE_MARKRESET_BUFFER_SIZE, sizeBytes);
    conf.setFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, percent);
    conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
    TaskAttemptID tid = new TaskAttemptID("cap", 1, TaskType.REDUCE, 0, 0);
    CAP.clear();
    long heap0 = usedAfterGc();
    BackupStore<BytesWritable, BytesWritable> bs = new BackupStore<BytesWritable, BytesWritable>(conf, tid);
    bs.reinitialize();                               // what ValueIterator.mark() does
    Object mc = get(bs, "memCache");
    Object rm = get(mc, "ramManager");
    Field fAvail = field(rm.getClass(), "availableSize");
    Object fc = get(bs, "fileCache");
    Field fActive = field(fc.getClass(), "isActive");
    int minSize = keyLen + valLen + WritableUtils.getVIntSize(keyLen) + WritableUtils.getVIntSize(valLen) + 18;

    byte[] k = new byte[keyLen], v = new byte[valLen];
    DataInputBuffer kb = new DataInputBuffer(), vb = new DataInputBuffer();
    long refusalIdx = -1;
    int refusalAvail = Integer.MIN_VALUE, availBefore = Integer.MIN_VALUE;
    for (int i = 0; i < n; i++) {
      kb.reset(k, 0, keyLen);
      vb.reset(v, 0, valLen);
      boolean wasActive = fActive.getBoolean(fc);
      if (!wasActive) availBefore = fAvail.getInt(rm);
      bs.write(kb, vb);
      if (!wasActive && fActive.getBoolean(fc)) {   // this record was refused memory: snapshot the operands
        refusalIdx = i;
        refusalAvail = fAvail.getInt(rm);
      }
    }
    bs.reset();                                      // closes last block / spill file into a segment
    long heap1 = usedAfterGc();

    int maxSize = (Integer) get(rm, "maxSize");
    int avail = fAvail.getInt(rm);
    IdentityHashMap<byte[], Boolean> arrays = new IdentityHashMap<byte[], Boolean>();
    List<Integer> arrLens = new ArrayList<Integer>();
    int memSegs = 0;
    long memSegLen = 0;
    for (Merger.Segment<BytesWritable, BytesWritable> s : bs.segmentList) {
      if (s.inMemory()) {
        memSegs++;
        memSegLen += s.getLength();
        byte[] b = s.getReader().buffer;
        if (b != null && !arrays.containsKey(b)) { arrays.put(b, Boolean.TRUE); arrLens.add(b.length); }
      }
    }
    Object dout = get(mc, "dataOut");
    long retained = 0;
    for (int len : arrLens) retained += len;
    long[] disk = new long[2];
    sizes(dir, disk);

    Field rsi = field(BackupStore.class, "readSegmentIndex");
    long count = 0, memServed = 0, lenMismatch = 0;
    while (bs.hasNext()) {
      int idx = rsi.getInt(bs);
      if (bs.segmentList.get(idx).inMemory()) memServed++;
      bs.next();
      DataInputBuffer val = bs.nextValue();
      if (val.getLength() - val.getPosition() != valLen) lenMismatch++;
      count++;
    }
    long mm = Runtime.getRuntime().maxMemory();
    int expFloat = (int) Math.min(mm * percent, Integer.MAX_VALUE);
    System.out.println("BSCAP," + label + ",size=" + sizeBytes + ",percent=" + percent + ",n=" + n
        + ",keyLen=" + keyLen + ",valLen=" + valLen + ",minSize=" + minSize
        + ",maxSize=" + maxSize + ",expFloat=" + expFloat + ",maxMemory=" + mm
        + ",accounted=" + ((long) maxSize - avail) + ",retained=" + retained + ",arrays=" + arrLens.size()
        + ",memSegs=" + memSegs + ",memSegLen=" + memSegLen + ",inMemRecs=" + memServed
        + ",diskRecs=" + (count - memServed) + ",disk=" + disk[0] + ",diskFiles=" + disk[1]
        + ",heapDelta=" + (heap1 - heap0) + ",count=" + count + ",lenMismatch=" + lenMismatch
        + ",doutNull=" + (dout == null)
        + ",refusalIdx=" + refusalIdx + ",refusalAvailBefore=" + availBefore + ",refusalAvail=" + refusalAvail
        + ",dbgNoSpace=" + CAP.noSpace.size() + ",dbgReserving=" + CAP.reserving
        + ",dbgUnreserving=" + CAP.unreserving + ",dbgMemBlock=" + CAP.memBlock
        + ",arrLens=" + summarize(arrLens));
    for (String m : CAP.noSpace) System.out.println("BSDBG," + label + "," + m);
    if (count != n) failures.add(label + " count " + count + " != " + n);
    if (lenMismatch != 0) failures.add(label + " lenMismatch " + lenMismatch);
    FileUtil.fullyDelete(dir);
  }

  private static String summarize(List<Integer> l) {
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

  static final int MIB = 1 << 20;

  @Test
  public void allArms() throws Exception {
    installCapture();
    instr();
    // A2 (ii): warm-up arm, discarded from every comparison (loads classes before the first heapDelta baseline)
    run("WARMUP", 4 * MIB, 0f, 4, 1019, 20000);
    int[] sizes = {0, 4 * MIB, 16 * MIB, 64 * MIB};
    for (int s : sizes) {
      run("S" + s + "-small", s, 0f, 4, 1019, 131072);
      run("S" + s + "-half", s, 0f, 4, 524291, 300);
      run("S" + s + "-large", s, 0f, 4, 2000000, 80);
    }
    run("P0.03125-small", 0, 0.03125f, 4, 1019, 131072);
    instr();
    Assert.assertTrue(failures.toString(), failures.isEmpty());
  }
}
