package org.apache.hadoop.mapred;

import java.io.File;
import java.io.IOException;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;

import org.apache.hadoop.fs.CommonConfigurationKeys;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapred.Counters.Counter;
import org.apache.hadoop.mapred.MapTask.MapOutputBuffer;
import org.apache.hadoop.mapred.Task.TaskReporter;
import org.apache.hadoop.mapreduce.MRConfig;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.apache.hadoop.mapreduce.TaskCounter;
import org.apache.hadoop.mapreduce.TaskType;
import org.apache.hadoop.util.Progress;
import org.junit.Test;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

/**
 * Stage-4 unit tier (B2 + A2) of order 46: mapreduce.task.spill.files.count.limit.
 * Prints readings; asserts nothing (the verdict is read from the printed lines).
 */
public class TestSpillCountDisk {
  static final int[] LIMITS = {-1, 0, 2, 5, 10, 60};
  static final int RECORDS = 40000;

  static Object field(Object o, String name) throws Exception {
    Class<?> c = o.getClass();
    while (c != null) {
      try {
        Field f = c.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(o);
      } catch (NoSuchFieldException e) {
        c = c.getSuperclass();
      }
    }
    throw new NoSuchFieldException(name);
  }

  static boolean isSpill(File f) {
    return f.getName().matches("spill\\d+\\.out");
  }

  /** [count, bytes] of spill files, plus file.out bytes. */
  static long[] list(File out) {
    long n = 0, b = 0, fo = 0;
    File[] fs = out.listFiles();
    if (fs != null) {
      for (File f : fs) {
        if (isSpill(f)) { n++; b += f.length(); }
        else if (f.getName().equals("file.out")) { fo = f.length(); }
      }
    }
    return new long[] {n, b, fo};
  }

  static List<Long> sizes(File out) {
    List<Long> r = new ArrayList<>();
    File[] fs = out.listFiles();
    if (fs != null) {
      List<File> l = new ArrayList<>();
      for (File f : fs) if (isSpill(f)) l.add(f);
      Collections.sort(l, (a, b) -> Integer.compare(num(a), num(b)));
      for (File f : l) r.add(f.length());
    }
    return r;
  }

  static int num(File f) {
    return Integer.parseInt(f.getName().replaceAll("\\D", ""));
  }

  static void waitIdle(Object mob) throws Exception {
    long end = System.currentTimeMillis() + 30000;
    while ((Boolean) field(mob, "spillInProgress") && System.currentTimeMillis() < end) {
      Thread.sleep(10);
    }
    if ((Boolean) field(mob, "spillInProgress")) System.out.println("SPILLCAP-WARN,spill still in progress after 30 s");
  }

  static class Sampler extends Thread {
    final File out;
    volatile boolean stop = false;
    long maxN = 0, maxB = 0, maxTot = 0, samples = 0;
    Sampler(File out) { this.out = out; setDaemon(true); }
    public void run() {
      while (!stop) {
        long[] l = list(out);
        samples++;
        maxN = Math.max(maxN, l[0]);
        maxB = Math.max(maxB, l[1]);
        maxTot = Math.max(maxTot, l[1] + l[2]);
        try { Thread.sleep(50); } catch (InterruptedException e) { return; }
      }
    }
  }

  @Test(timeout = 1200000)
  public void testSpillCountDisk() throws Exception {
    File root = new File(System.getProperty("spillcap.root",
        System.getProperty("test.build.data", "/tmp")), "spillcap");
    FileUtil.fullyDelete(root);
    root.mkdirs();
    System.out.println("SPILLCAP-JVM,maxMemory=" + Runtime.getRuntime().maxMemory() + ",root=" + root.getAbsolutePath()
        + ",java=" + System.getProperty("java.version"));
    for (int L : LIMITS) {
      try {
        runArm(root, L);
      } catch (Throwable t) {
        System.out.println("SPILLCAP-ERR," + L + "," + t);
        t.printStackTrace(System.out);
      }
    }
    FileUtil.fullyDelete(root);
  }

  void runArm(File root, int L) throws Exception {
    File dir = new File(root, "L" + L);
    FileUtil.fullyDelete(dir);
    dir.mkdirs();
    JobConf conf = new JobConf();
    conf.set(CommonConfigurationKeys.FS_PERMISSIONS_UMASK_KEY, "077");
    conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
    conf.setInt(MRJobConfig.SPILL_FILES_COUNT_LIMIT, L);
    conf.setInt(MRJobConfig.IO_SORT_MB, 1);
    conf.setFloat(MRJobConfig.MAP_SORT_SPILL_PERCENT, 0.8f);
    conf.setInt(MRJobConfig.IO_SORT_FACTOR, 100);
    conf.setBoolean(MRJobConfig.MAP_OUTPUT_COMPRESS, false);
    conf.setNumReduceTasks(1);
    conf.setMapOutputKeyClass(Text.class);
    conf.setMapOutputValueClass(Text.class);
    MapOutputFile mof = new MROutputFiles();
    mof.setConf(conf);
    TaskAttemptID attemptId = new TaskAttemptID("12345", 1, TaskType.MAP, 1, 1);
    MapTask mockTask = mock(MapTask.class);
    doReturn(mof).when(mockTask).getMapOutputFile();
    doReturn(attemptId).when(mockTask).getTaskID();
    doReturn(new Progress()).when(mockTask).getSortPhase();
    TaskReporter rep = mock(TaskReporter.class);
    final Map<Object, Counter> counters = new ConcurrentHashMap<>();
    doAnswer(inv -> counters.computeIfAbsent(inv.getArgument(0), k -> new Counter()))
        .when(rep).getCounter(any(TaskCounter.class));
    MapOutputCollector.Context ctx = new MapOutputCollector.Context(mockTask, conf, rep);
    MapOutputBuffer<Text, Text> mob = new MapOutputBuffer<>();
    mob.init(ctx);
    int limitRead = (Integer) field(mob, "spillFilesCountLimit");

    Random rnd = new Random(42);
    StringBuilder vb = new StringBuilder();
    for (int i = 0; i < 990; i++) vb.append((char) ('a' + rnd.nextInt(26)));
    Text value = new Text(vb.toString());
    Text key = new Text();
    char[] kc = new char[10];

    String threw = "N", where = "-", cause = "";
    int atRecord = -1;
    long t0 = System.currentTimeMillis();
    int i = 0;
    try {
      for (i = 0; i < RECORDS; i++) {
        for (int j = 0; j < 10; j++) kc[j] = (char) ('a' + rnd.nextInt(26));
        key.set(new String(kc));
        mob.collect(key, value, 0);
      }
    } catch (IOException e) {
      threw = "Y"; where = "collect"; atRecord = i;
      cause = e.getMessage() + " / " + (e.getCause() == null ? "" : e.getCause().getMessage());
    }
    waitIdle(mob);
    File out = new File(dir, "output");
    long[] pre = list(out);
    List<Long> sz = sizes(out);
    long smin = sz.isEmpty() ? 0 : Collections.min(sz), smax = sz.isEmpty() ? 0 : Collections.max(sz);
    long ssum = 0;
    for (long x : sz) ssum += x;
    long smean = sz.isEmpty() ? 0 : ssum / sz.size();
    System.out.println("SPILLCAP-PRE," + L + ",records=" + (threw.equals("Y") ? atRecord : RECORDS)
        + ",numSpills=" + mob.numSpills + ",mapOutputBytes=" + counters.get(TaskCounter.MAP_OUTPUT_BYTES).getValue()
        + ",mapOutputRecords=" + counters.get(TaskCounter.MAP_OUTPUT_RECORDS).getValue());
    Sampler s = null;
    if (threw.equals("N")) {
      s = new Sampler(out);
      s.start();
      try {
        mob.flush();
      } catch (IOException e) {
        threw = "Y"; where = "flush";
        cause = e.getMessage() + " / " + (e.getCause() == null ? "" : e.getCause().getMessage());
      }
      Thread.sleep(120);
      s.stop = true;
      s.join(5000);
    }
    waitIdle(mob);
    long[] post = list(out);
    long elapsed = System.currentTimeMillis() - t0;
    System.out.println("SPILLCAP," + L + "," + limitRead + "," + threw + "," + where + "," + atRecord + ","
        + mob.numSpills + "," + pre[0] + "," + pre[1] + "," + post[0] + "," + post[1] + "," + post[2] + ","
        + (s == null ? -1 : s.maxN) + "," + (s == null ? -1 : s.maxB) + "," + (s == null ? -1 : s.maxTot) + ","
        + smin + "," + smax + "," + smean + "," + elapsed + ",\"" + cause + "\"");
    StringBuilder sl = new StringBuilder("SPILLCAP-SIZES," + L);
    for (long x : sz) sl.append(',').append(x);
    System.out.println(sl);
    if (s != null) System.out.println("SPILLCAP-SAMPLER," + L + ",samples=" + s.samples);
    try { mob.close(); } catch (Throwable t) { System.out.println("SPILLCAP-WARN,close," + t); }
    Thread st = (Thread) field(mob, "spillThread");
    st.interrupt();
    st.join(5000);
    System.out.println("SPILLCAP-THREAD," + L + ",spillThreadAlive=" + st.isAlive());
    FileUtil.fullyDelete(dir);
  }
}
