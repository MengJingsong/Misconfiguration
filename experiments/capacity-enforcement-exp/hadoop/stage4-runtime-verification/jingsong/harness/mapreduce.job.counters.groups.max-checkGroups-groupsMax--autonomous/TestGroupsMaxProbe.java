package org.apache.hadoop.mapreduce.counters;

import java.io.*;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.mapreduce.CounterGroup;
import org.apache.hadoop.mapreduce.Counters;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.junit.Assert;
import org.junit.BeforeClass;
import org.junit.Test;

public class TestGroupsMaxProbe {
  static int env(String k, int d) { String v = System.getenv(k); return v == null ? d : Integer.parseInt(v); }
  static final int GMAX = env("PROBE_GMAX", 50), G = env("PROBE_G", 2000),
      K = env("PROBE_K", 200), CMAX = env("PROBE_CMAX", 1000000);
  static final String MODE = System.getenv().getOrDefault("PROBE_MODE", "run");
  static final String FILE = System.getenv("PROBE_FILE");   // serialized Counters with G groups

  @BeforeClass public static void init() {
    Configuration conf = new Configuration(false);
    conf.setInt(MRJobConfig.COUNTER_GROUPS_MAX_KEY, GMAX);
    conf.setInt(MRJobConfig.COUNTERS_MAX_KEY, CMAX);
    Limits.init(conf);                       // must run before anything touches Limits
    Assert.assertEquals(GMAX, Limits.getGroupsMax());
    Assert.assertEquals(CMAX, Limits.getCountersMax());
  }

  static int userGroups(Counters c) {
    int n = 0; for (CounterGroup g : c) if (g.getName().startsWith("probe.g")) n++; return n;
  }
  /** returns index i (0-based) at which findCounter threw, or -1 */
  static int fill(Counters c) {
    for (int i = 0; i < G; i++) {
      try { c.findCounter("probe.g" + i, "c").increment(1); }
      catch (LimitExceededException e) {
        Throwable r = e; while (r.getCause() != null) r = r.getCause();
        System.out.println("PROBE exception at i=" + i + " root=" + r.getMessage());
        return i;
      }
    }
    return -1;
  }
  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @Test public void findCounterPath() throws Exception {
    if (!"run".equals(MODE)) return;
    Counters c = new Counters();
    int at = fill(c);
    System.out.println("PROBE gmax=" + GMAX + " G=" + G + " cmax=" + CMAX + " throwAt=" + at
        + " userGroups=" + userGroups(c) + " violation=" + c.limits().violation());
  }

  @Test public void heapPerInstance() throws Exception {
    if (!"run".equals(MODE)) return;
    long before = usedAfterGc();
    List<Counters> keep = new ArrayList<>();
    for (int k = 0; k < K; k++) { Counters c = new Counters(); fill(c); keep.add(c); }
    long after = usedAfterGc();
    System.out.println("PROBE gmax=" + GMAX + " G=" + G + " K=" + K + " groupsPerInstance="
        + userGroups(keep.get(0)) + " heapDelta=" + (after - before)
        + " bytesPerInstance=" + (after - before) / K);
    Assert.assertEquals(K, keep.size());
  }

  @Test public void readFieldsPath() throws Exception {
    if ("write".equals(MODE)) {                 // run once with PROBE_GMAX >= PROBE_G
      Counters c = new Counters(); Assert.assertEquals(-1, fill(c));
      try (DataOutputStream out = new DataOutputStream(new FileOutputStream(FILE))) { c.write(out); }
      System.out.println("PROBE wrote " + userGroups(c) + " groups to " + FILE);
      return;
    }
    if (FILE == null || !new File(FILE).exists()) return;
    Counters r = new Counters();
    String outcome = "accepted";
    try (DataInputStream in = new DataInputStream(new FileInputStream(FILE))) { r.readFields(in); }
    catch (LimitExceededException e) { outcome = "rejected: " + e; }
    System.out.println("PROBE readFields gmax=" + GMAX + " outcome=" + outcome
        + " userGroupsInPartialObject=" + userGroups(r));
  }
}
