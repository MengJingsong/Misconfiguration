package org.apache.hadoop.mapreduce.v2.hs;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.apache.hadoop.fs.Path;
import org.apache.hadoop.mapreduce.v2.api.records.JobId;
import org.apache.hadoop.mapreduce.v2.jobhistory.FileNameIndexUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobHistoryUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobIndexInfo;
import org.apache.hadoop.mapreduce.v2.util.MRBuilderUtils;
import org.junit.Assert;
import org.junit.Test;

/**
 * Stage-4 unit tier for order 56 (mapreduce.jobhistory.joblist.cache.size), case file B2 + A1-A4 (2026-12-03).
 * One arm per surefire JVM (-Dtest=TestJobListCacheHeap#testX). Prints one JLC line per arm.
 */
public class TestJobListCacheHeap {
  private static final long TS = 1764720000000L;
  private static final long MAX_AGE = 604800000L;
  private static final String DONE = "hdfs://localhost:9000/tmp/hadoop-yarn/staging/history/done/2026/12/03/";
  private static final String INTER = "hdfs://localhost:9000/tmp/hadoop-yarn/staging/history/done_intermediate/user01/";
  private static final String[] CLASSES = {
      "org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager$HistoryFileInfo",
      "org.apache.hadoop.fs.Path",
      "java.net.URI",
      "org.apache.hadoop.mapreduce.v2.jobhistory.JobIndexInfo",
      "org.apache.hadoop.mapreduce.v2.api.records.impl.pb.JobIdPBImpl",
      "java.util.concurrent.ConcurrentSkipListMap$Node",
      "Total"};

  private final HistoryFileManager hfm = new HistoryFileManager();

  private static String pad(String s) {
    StringBuilder sb = new StringBuilder(s);
    while (sb.length() < 50) {
      sb.append('x');
    }
    return sb.toString();
  }

  private HistoryFileManager.HistoryFileInfo make(long ts, int seq, boolean inDone, long now) throws Exception {
    JobId jobId = MRBuilderUtils.newJobId(ts, 1, seq);
    JobIndexInfo ji = new JobIndexInfo(now - 60000L, now, "user01", pad("synthetic-" + seq), jobId, 10, 1,
        "SUCCEEDED", "default");
    String name = FileNameIndexUtils.getDoneFileName(ji);
    String dir = inDone ? DONE + JobHistoryUtils.serialNumberDirectoryComponent(jobId, "%09d") + "/" : INTER;
    Path hist = new Path(dir + name);
    JobIndexInfo parsed = FileNameIndexUtils.getIndexInfo(hist.getName());
    Path conf = new Path(hist.getParent(), JobHistoryUtils.getIntermediateConfFileName(parsed.getJobId()));
    Path summ = new Path(hist.getParent(), JobHistoryUtils.getIntermediateSummaryFileName(parsed.getJobId()));
    return hfm.createHistoryFileInfo(hist, conf, summ, parsed, inDone);
  }

  /** jcmd GC.class_histogram on this JVM (forces a full GC). Returns class -> {instances, bytes}. */
  private static Map<String, long[]> histogram(String tag) throws Exception {
    // A9 (2026-12-03): settle finalizable garbage first (gc + runFinalization x3), as in both readings.
    for (int i = 0; i < 3; i++) {
      System.gc();
      System.runFinalization();
      Thread.sleep(100);
    }
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    String jcmd = new File(System.getProperty("java.home")).getParent() + "/bin/jcmd";
    Process p = new ProcessBuilder(jcmd, pid, "GC.class_histogram").redirectErrorStream(true).start();
    Map<String, long[]> m = new HashMap<String, long[]>();
    Pattern row = Pattern.compile("^\\s*\\d+:\\s+(\\d+)\\s+(\\d+)\\s+(\\S+)");
    Pattern tot = Pattern.compile("^Total\\s+(\\d+)\\s+(\\d+)");
    BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"));
    String line;
    while ((line = r.readLine()) != null) {
      Matcher a = row.matcher(line);
      if (a.find()) {
        if (m.size() < 12) {
          System.out.println("JLC-HTOP," + tag + "," + a.group(3) + "," + a.group(1) + "," + a.group(2));
        }
        m.put(a.group(3), new long[] {Long.parseLong(a.group(1)), Long.parseLong(a.group(2))});
        continue;
      }
      Matcher b = tot.matcher(line);
      if (b.find()) {
        m.put("Total", new long[] {Long.parseLong(b.group(1)), Long.parseLong(b.group(2))});
      }
    }
    Assert.assertEquals(0, p.waitFor());
    Assert.assertTrue("histogram has no Total line", m.containsKey("Total"));
    return m;
  }

  private static long count(Map<String, long[]> h, String c) {
    long[] v = h.get(c);
    return v == null ? 0 : ("Total".equals(c) ? v[1] : v[0]);
  }

  private static long usedAfterGc() throws Exception {
    for (int i = 0; i < 3; i++) {
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private void run(String arm, int maxSize, int n, boolean inDone) throws Exception {
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gc.append(g.getName()).append('+');
    }
    long maxMem = Runtime.getRuntime().maxMemory();
    System.out.println("JLC-JVM," + arm + ",maxMemory=" + maxMem + ",gc=" + gc + ",java=" + System.getProperty("java.version"));
    long now = System.currentTimeMillis();
    histogram("attach");
    // Warm-up: load classes and the eviction path, then drop.
    HistoryFileManager.JobListCache warm = new HistoryFileManager.JobListCache(100, MAX_AGE);
    for (int i = 1; i <= 2000; i++) {
      warm.addIfAbsent(make(TS - 1, i, true, now));
    }
    Assert.assertEquals(100, warm.size());
    warm = null;
    histogram("settle");
    Map<String, long[]> h0 = histogram("before");
    long used0 = usedAfterGc();
    System.out.println("JLC-BEGIN," + arm);
    HistoryFileManager.JobListCache cache = new HistoryFileManager.JobListCache(maxSize, MAX_AGE);
    long t0 = System.nanoTime();
    for (int i = 1; i <= n; i++) {
      cache.addIfAbsent(make(TS, i, inDone, now));
    }
    long insertMs = (System.nanoTime() - t0) / 1000000L;
    System.out.println("JLC-END," + arm + ",insertMs=" + insertMs);
    int size = cache.size();
    int minSeq = Integer.MAX_VALUE, maxSeq = Integer.MIN_VALUE, valuesSize;
    {
      List<HistoryFileManager.HistoryFileInfo> vals = new ArrayList<HistoryFileManager.HistoryFileInfo>(cache.values());
      valuesSize = vals.size();
      for (HistoryFileManager.HistoryFileInfo f : vals) {
        int s = f.getJobId().getId();
        minSeq = Math.min(minSeq, s);
        maxSeq = Math.max(maxSeq, s);
      }
      vals = null;
    }
    Map<String, long[]> h1 = histogram("after");
    long used1 = usedAfterGc();
    StringBuilder sb = new StringBuilder("JLC,").append(arm).append(',').append(maxSize).append(',').append(n)
        .append(',').append(size).append(',').append(valuesSize);
    for (String c : CLASSES) {
      sb.append(',').append(count(h0, c)).append(',').append(count(h1, c));
    }
    long d = count(h1, "Total") - count(h0, "Total");
    sb.append(',').append(d).append(',').append(used0).append(',').append(used1).append(',').append(used1 - used0)
        .append(',').append(size == 0 ? 0 : d / size).append(',').append(n == 0 ? 0 : minSeq).append(',')
        .append(n == 0 ? 0 : maxSeq).append(',').append(insertMs).append(',').append(maxMem).append(',').append(gc);
    System.out.println(sb);
    // keep the cache reachable until after the "after" readings
    System.out.println("JLC-HOLD," + arm + "," + cache.size());
    cache = null;
    System.gc();
  }

  @Test
  public void testBaseline() throws Exception {
    run("baseline", 1000, 0, true);
  }

  @Test
  public void testCap1000() throws Exception {
    run("cap1000", 1000, 200000, true);
  }

  @Test
  public void testCap10000() throws Exception {
    run("cap10000", 10000, 200000, true);
  }

  @Test
  public void testCap100000() throws Exception {
    run("cap100000", 100000, 200000, true);
  }

  @Test
  public void testUncapped() throws Exception {
    run("uncapped", Integer.MAX_VALUE, 200000, true);
  }

  @Test
  public void testIntermediateBypass() throws Exception {
    run("bypass", 10000, 20000, false);
  }
}
