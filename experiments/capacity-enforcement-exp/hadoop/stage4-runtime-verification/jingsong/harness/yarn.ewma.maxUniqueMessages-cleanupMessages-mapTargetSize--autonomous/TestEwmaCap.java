/*
 * Stage-4 unit tier (B2 + A2-A4, 2026-12-05) for order 59, yarn.ewma.maxUniqueMessages.
 * Lives only in the run's source copy. One arm per surefire JVM (A2).
 */
package org.apache.hadoop.yarn.util;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.SortedMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.apache.log4j.spi.LoggingEvent;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class TestEwmaCap {

  private static final int K = 50000;
  private static final String PE =
      "org.apache.hadoop.yarn.util.Log4jWarningErrorMetricsAppender$PurgeElement";
  private static final String[] CLASSES = {PE, "java.util.TreeMap", "java.util.TreeMap$Entry",
      "java.util.HashMap$Node", "Total"};
  private static final String PAD;
  static {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < 200; i++) {
      sb.append('p');
    }
    PAD = sb.toString();
  }

  private static Map<String, long[]> histogram(String tag) throws Exception {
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
    int n = 0;
    while ((line = r.readLine()) != null) {
      Matcher a = row.matcher(line);
      if (a.find()) {
        if (n++ < 10) {
          System.out.println("EWMA-HTOP," + tag + "," + a.group(3) + "," + a.group(1) + "," + a.group(2));
        }
        m.put(a.group(3), new long[] {Long.parseLong(a.group(1)), Long.parseLong(a.group(2))});
        continue;
      }
      Matcher b = tot.matcher(line);
      if (b.find()) {
        m.put("Total", new long[] {Long.parseLong(b.group(1)), Long.parseLong(b.group(2))});
      }
    }
    assertEquals(0, p.waitFor());
    assertTrue(m.containsKey("Total"), "histogram has no Total line");
    StringBuilder sb = new StringBuilder("EWMA-H,").append(tag);
    for (String c : CLASSES) {
      sb.append(',').append(count(m, c));
    }
    System.out.println(sb);
    // A9 (2026-12-05): return only the counts used, so a held reading does not retain the full histogram map
    Map<String, long[]> small = new HashMap<String, long[]>();
    for (String c : CLASSES) {
      if (m.containsKey(c)) {
        small.put(c, m.get(c));
      }
    }
    return small;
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

  private static String gcNames() {
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gc.append(g.getName()).append('+');
    }
    return gc.toString();
  }

  private static Logger floodLogger(Log4jWarningErrorMetricsAppender a) {
    Logger lg = Logger.getLogger("ewma.flood");
    lg.removeAllAppenders();
    lg.setAdditivity(false);
    lg.setLevel(Level.WARN);
    lg.addAppender(a);
    return lg;
  }

  private static int size(Log4jWarningErrorMetricsAppender a) {
    synchronized (a.lock) {
      return a.warnings.size();
    }
  }

  private static void warmUp() throws Exception {
    Log4jWarningErrorMetricsAppender w = new Log4jWarningErrorMetricsAppender(3600, 86400, 5);
    Logger lg = floodLogger(w);
    for (int i = 0; i < 200; i++) {
      lg.warn("warmup-" + i + "-" + PAD);
    }
    Thread.sleep(500);
    w.getWarningMessagesAndCounts(Collections.singletonList(0L));
    lg.removeAppender(w);
    w.cleanupTimer.cancel();
  }

  private void run(String arm, int n, int k) throws Exception {
    long maxMem = Runtime.getRuntime().maxMemory();
    System.out.println("EWMA-JVM," + arm + ",maxMemory=" + maxMem + ",gc=" + gcNames()
        + ",java=" + System.getProperty("java.version"));
    histogram("attach");
    warmUp();
    Log4jWarningErrorMetricsAppender app = new Log4jWarningErrorMetricsAppender(3600, 86400, n);
    Logger lg = floodLogger(app);
    histogram("settle");
    Map<String, long[]> h0 = histogram("before");
    long used0 = usedAfterGc();
    System.out.println("EWMA-BEGIN," + arm);
    int peak = 0;
    long t0 = System.nanoTime();
    for (int i = 0; i < k; i++) {
      lg.warn("ewma-msg-" + i + "-" + PAD);
      int s = size(app);
      if (s > peak) {
        peak = s;
      }
    }
    long floodMs = (System.nanoTime() - t0) / 1000000L;
    System.out.println("EWMA-END," + arm + ",floodMs=" + floodMs);
    Thread.sleep(2000);
    int settledMap;
    int settledPurge;
    synchronized (app.lock) {
      settledMap = app.warnings.size();
      settledPurge = app.warningsPurgeInformation.size();
    }
    Map<String, long[]> hs = histogram("settled");
    System.out.println("EWMA-SETTLED," + arm + "," + settledMap + "," + settledPurge + "," + count(hs, PE) + ","
        + count(hs, "Total") + "," + (count(hs, "Total") - count(h0, "Total")));
    int ui = app.getWarningMessagesAndCounts(Collections.singletonList(0L)).get(0).size();
    int postUi = size(app);
    Map<String, long[]> h1 = histogram("after-ui");
    long used1 = usedAfterGc();
    long d = count(h1, "Total") - count(h0, "Total");
    StringBuilder sb = new StringBuilder("EWMA,").append(arm).append(',').append(n).append(',').append(k)
        .append(',').append(peak).append(',').append(settledMap).append(',').append(settledPurge).append(',')
        .append(ui).append(',').append(postUi);
    for (String c : CLASSES) {
      sb.append(',').append(count(h0, c)).append(',').append(count(h1, c));
    }
    sb.append(',').append(d).append(',').append(used0).append(',').append(used1).append(',')
        .append(used1 - used0).append(',').append(ui == 0 ? 0 : d / ui).append(',').append(floodMs)
        .append(',').append(maxMem).append(',').append(gcNames());
    System.out.println(sb);
    System.out.println("EWMA-HOLD," + arm + "," + size(app));
    lg.removeAppender(app);
    app.cleanupTimer.cancel();
  }

  @Test
  public void testBaseline() throws Exception {
    run("baseline", 250, 0);
  }

  @Test
  public void testCap10() throws Exception {
    run("cap10", 10, K);
  }

  @Test
  public void testCap250() throws Exception {
    run("cap250", 250, K);
  }

  @Test
  public void testCap2000() throws Exception {
    run("cap2000", 2000, K);
  }

  @Test
  public void testControl() throws Exception {
    run("control", Integer.MAX_VALUE / 2, K);
  }

  @Test
  public void testRepeatBypass() throws Exception {
    System.out.println("EWMA-JVM,repeat,maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc=" + gcNames()
        + ",java=" + System.getProperty("java.version"));
    histogram("attach");
    warmUp();
    Log4jWarningErrorMetricsAppender app =
        new Log4jWarningErrorMetricsAppender(3600, Long.MAX_VALUE / 2000, 10);
    Logger lg = floodLogger(app);
    histogram("settle");
    Map<String, long[]> h0 = histogram("before");
    String fqcn = Logger.class.getName();
    for (long t = 1; t <= 100000; t++) {
      app.doAppend(new LoggingEvent(fqcn, lg, t * 1000, Level.WARN, "same-msg", null));
    }
    int inner;
    synchronized (app.lock) {
      inner = app.warnings.get("same-msg").size();
    }
    app.new ErrorAndWarningsCleanup().cleanupMessages(app.warnings, app.warningsPurgeInformation, 50000L, 10);
    int innerAfter;
    int warnings;
    int ts;
    synchronized (app.lock) {
      SortedMap<Long, Integer> m = app.warnings.get("same-msg");
      innerAfter = m == null ? -1 : m.size();
      warnings = app.warnings.size();
      ts = app.warningsTimestampCount.size();
    }
    Map<String, long[]> h1 = histogram("after");
    long d = count(h1, "Total") - count(h0, "Total");
    System.out.println("EWMA2," + inner + "," + innerAfter + "," + warnings + "," + ts + ","
        + count(h0, "Total") + "," + count(h1, "Total") + "," + d);
    System.out.println("EWMA-HOLD,repeat," + size(app));
    lg.removeAppender(app);
    app.cleanupTimer.cancel();
  }
}
