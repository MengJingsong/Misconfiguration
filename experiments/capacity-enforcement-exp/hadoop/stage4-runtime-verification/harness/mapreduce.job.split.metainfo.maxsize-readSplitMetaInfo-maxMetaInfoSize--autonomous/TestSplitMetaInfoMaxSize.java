package org.apache.hadoop.mapreduce.split;

import java.io.BufferedReader;
import java.io.EOFException;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.Writable;
import org.apache.hadoop.io.WritableUtils;
import org.apache.hadoop.mapreduce.InputSplit;
import org.apache.hadoop.mapreduce.JobID;
import org.apache.hadoop.mapreduce.JobSubmissionFiles;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;

/** Stage-4 harness for mapreduce.job.split.metainfo.maxsize (case B2, amendments A1-A3). */
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestSplitMetaInfoMaxSize {

  public static class EmptySplit extends InputSplit implements Writable {
    public void write(java.io.DataOutput out) {}
    public void readFields(java.io.DataInput in) {}
    public long getLength() { return 0L; }
    public String[] getLocations() { return new String[0]; }
  }

  static final String KEY = "mapreduce.job.split.metainfo.maxsize";
  static final String[] HCLASSES = {
      "org.apache.hadoop.mapreduce.split.JobSplit$TaskSplitMetaInfo",
      "org.apache.hadoop.mapreduce.split.JobSplit$TaskSplitIndex",
      "org.apache.hadoop.mapreduce.split.JobSplit$SplitMetaInfo",
      "[Lorg.apache.hadoop.mapreduce.split.JobSplit$TaskSplitMetaInfo;",
      "[Ljava.lang.String;"};
  static Object held; // keeps the returned array reachable for the "after" histogram

  static final com.sun.management.ThreadMXBean TMX =
      (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  static long alloc() { return TMX.getThreadAllocatedBytes(Thread.currentThread().getId()); }

  static long used() {
    System.gc(); System.gc();
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  /** class name -> {instances, bytes} from jmap -histo:live on this JVM. */
  static Map<String, long[]> histo() throws Exception {
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    String jmap = System.getProperty("java.home") + "/../bin/jmap";
    Process p = new ProcessBuilder(jmap, "-histo:live", pid).redirectErrorStream(true).start();
    Map<String, long[]> m = new HashMap<>();
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length >= 4 && f[0].endsWith(":")) {
          m.put(f[3], new long[]{Long.parseLong(f[1]), Long.parseLong(f[2])});
        }
      }
    }
    if (p.waitFor() != 0 || m.isEmpty()) throw new IllegalStateException("jmap failed");
    return m;
  }

  static long[] get(Map<String, long[]> m, String c) {
    long[] v = m.get(c); return v == null ? new long[]{0, 0} : v;
  }

  static Path dirFor(Configuration conf, int n) {
    return new Path(System.getProperty("test.build.data", "/tmp"), "o53-split-" + n);
  }

  static long writeSplits(Configuration conf, int n) throws Exception {
    FileSystem fs = FileSystem.getLocal(conf);
    Path dir = dirFor(conf, n);
    fs.delete(dir, true);
    List<InputSplit> splits = new ArrayList<>(n);
    for (int i = 0; i < n; i++) splits.add(new EmptySplit());
    JobSplitWriter.createSplitFiles(dir, conf, fs, splits);
    return fs.getFileStatus(JobSubmissionFiles.getJobSplitMetaFile(dir)).getLen();
  }

  static String measure(Configuration conf, int n, long len, long L, int rep, Path dir) throws Exception {
    FileSystem fs = FileSystem.getLocal(conf);
    conf.setLong(KEY, L);
    held = null;
    Map<String, long[]> h0 = histo();
    long u0 = used();
    String thrown = "none", msg = "";
    int infos = -1;
    long a0 = alloc();
    try {
      JobSplit.TaskSplitMetaInfo[] r = SplitMetaInfoReader.readSplitMetaInfo(new JobID("o53", 1), fs, conf, dir);
      long a1 = alloc();
      held = r; infos = r.length;
      a0 = a1 - a0;
    } catch (Exception e) {
      long a1 = alloc();
      a0 = a1 - a0;
      thrown = e.getClass().getName(); msg = String.valueOf(e.getMessage()).replace('\n', ' ');
    }
    long u1 = used();
    Map<String, long[]> h1 = histo();
    long rh = 0;
    for (String c : HCLASSES) rh += get(h1, c)[1] - get(h0, c)[1];
    long dT = get(h1, HCLASSES[0])[0] - get(h0, HCLASSES[0])[0];
    held = null;
    return "CASE N=" + n + " len=" + len + " L=" + L + " rep=" + rep + " thrown=" + thrown + " msg=" + msg
        + " infos=" + infos + " alloc=" + a0 + " retainedHisto=" + rh + " dTSMI=" + dT + " retainedBytes=" + (u1 - u0);
  }

  @Test
  public void testLimitSweep() throws Exception {
    System.out.println("JVM maxHeap=" + Runtime.getRuntime().maxMemory() + " gcs="
        + Arrays.toString(ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName()).toArray())
        + " java=" + System.getProperty("java.version"));
    if (!TMX.isThreadAllocatedMemoryEnabled()) TMX.setThreadAllocatedMemoryEnabled(true);
    Configuration conf = new Configuration();
    conf.getLong(KEY, 0); // A2.1 warm-up: load default resources
    FileSystem fs = FileSystem.getLocal(conf);
    int[] Ns = {10000, 100000, 200000};
    try {
      for (int n : Ns) {
        long len = writeSplits(conf, n);
        Path dir = dirFor(conf, n);
        System.out.println("FILE N=" + n + " len=" + len);
        // A2.1 warm-up: one unmeasured accepted read and one unmeasured rejected read
        conf.setLong(KEY, -1);
        SplitMetaInfoReader.readSplitMetaInfo(new JobID("o53", 0), fs, conf, dir);
        conf.setLong(KEY, 1);
        try { SplitMetaInfoReader.readSplitMetaInfo(new JobID("o53", 0), fs, conf, dir); } catch (Exception ignored) { }
        long[] Ls = {len - 1, len, len + 1, 10000000L, 0L, -1L, len / 2};
        for (long L : Ls) {
          for (int rep = 1; rep <= 3; rep++) {
            System.out.println(measure(conf, n, len, L, rep, dir));
          }
        }
        fs.delete(dir, true);
      }
    } finally {
      for (int n : Ns) fs.delete(dirFor(conf, n), true);
    }
  }

  @Test
  public void testZBypassHeaderCount() throws Exception {
    if (!TMX.isThreadAllocatedMemoryEnabled()) TMX.setThreadAllocatedMemoryEnabled(true);
    Configuration conf = new Configuration();
    conf.getLong(KEY, 0);
    FileSystem fs = FileSystem.getLocal(conf);
    Path dir = new Path(System.getProperty("test.build.data", "/tmp"), "o53-bypass");
    fs.delete(dir, true);
    fs.mkdirs(dir);
    try {
      Path meta = JobSubmissionFiles.getJobSplitMetaFile(dir);
      try (FSDataOutputStream out = fs.create(meta)) {
        out.write(JobSplit.META_SPLIT_FILE_HEADER);
        WritableUtils.writeVInt(out, 1);
        WritableUtils.writeVInt(out, 50_000_000);
      }
      long len = fs.getFileStatus(meta).getLen();
      conf.setLong(KEY, 10000000L);
      for (int rep = 1; rep <= 3; rep++) {
        String thrown = "none", msg = "";
        long a0 = alloc();
        try {
          SplitMetaInfoReader.readSplitMetaInfo(new JobID("o53", 2), fs, conf, dir);
        } catch (Exception e) {
          thrown = e.getClass().getName(); msg = String.valueOf(e.getMessage());
        }
        long a = alloc() - a0;
        System.out.println("BYPASS len=" + len + " L=10000000 rep=" + rep + " thrown=" + thrown + " msg=" + msg
            + " alloc=" + a + " eof=" + thrown.equals(EOFException.class.getName()));
      }
    } finally {
      fs.delete(dir, true);
    }
  }
}
