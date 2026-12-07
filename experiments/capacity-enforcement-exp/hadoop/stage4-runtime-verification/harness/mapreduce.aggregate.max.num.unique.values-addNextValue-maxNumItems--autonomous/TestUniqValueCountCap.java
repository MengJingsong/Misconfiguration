package org.apache.hadoop.mapreduce.lib.aggregate;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.Text;
import org.junit.Assert;
import org.junit.Test;

/** Stage-4 T1 (case B2 + A2/A3): UniqValueCount cap vs retained heap. */
public class TestUniqValueCountCap {
  private static final MemoryMXBean MX = ManagementFactory.getMemoryMXBean();
  private static final int N = 2000000;
  private static final long MB = 1000000L;

  private static long used() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(100); }
    return MX.getHeapMemoryUsage().getUsed();
  }

  private static long[] arm(String name, int rep, String c, int mod) throws Exception {
    Configuration conf = new Configuration(false);
    if (!"unset".equals(c)) {
      conf.setLong(UniqValueCount.MAX_NUM_UNIQUE_VALUES, Long.parseLong(c));
    }
    long base = used();
    ValueAggregator agg = ValueAggregatorBaseDescriptor.generateValueAggregator(
        ValueAggregatorBaseDescriptor.UNIQ_VALUE_COUNT,
        conf.getLong(UniqValueCount.MAX_NUM_UNIQUE_VALUES, Long.MAX_VALUE));
    for (int i = 0; i < N; i++) {
      agg.addNextValue(new Text(String.format("%012d", mod > 0 ? i % mod : i)));
    }
    long after = used();
    int size = ((UniqValueCount) agg).getUniqueItems().size();
    String report = agg.getReport();
    long delta = after - base;
    int distinct = mod > 0 ? mod : N;
    System.out.println("UNIQCAP arm=" + name + " rep=" + rep + " c=" + c + " N=" + N
        + " distinct=" + distinct + " size=" + size + " report=" + report
        + " deltaBytes=" + delta + " bytesPerEntry=" + (size > 0 ? delta / size : 0)
        + " base=" + base + " after=" + after);
    System.out.flush();
    return new long[] {size, delta};
  }

  @Test
  public void testCap() throws Exception {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.println("UNIQCAP-JVM maxMemory=" + Runtime.getRuntime().maxMemory()
        + " gc=" + gcs + " java=" + System.getProperty("java.version")
        + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
    String[] cs = {"unset", "0", "1000", "100000", "1000000"};
    Map<String, long[]> r = new HashMap<>();
    for (int rep = 1; rep <= 2; rep++) {
      for (String c : cs) {
        r.put(c + "#" + rep, arm(c, rep, c, 0));
      }
    }
    long[] d10 = arm("D10", 1, "unset", 10);

    List<String> fails = new ArrayList<>();
    for (int rep = 1; rep <= 2; rep++) {
      for (String c : cs) {
        long[] x = r.get(c + "#" + rep);
        long expSize = ("unset".equals(c) || "0".equals(c)) ? N
            : Math.min(N, Long.parseLong(c) + 1);
        if (x[0] != expSize) fails.add(c + "#" + rep + " size " + x[0] + " != " + expSize);
        long d = x[1];
        if ("1000".equals(c)) {
          if (Math.abs(d) >= MB) fails.add(c + "#" + rep + " |delta| " + d + " >= 1 MB");
        } else {
          double bpe = (double) d / x[0];
          if (bpe < 75 || bpe > 150) fails.add(c + "#" + rep + " bytes/entry " + bpe + " outside 75-150");
        }
        if ("1000000".equals(c)) {
          double ratio = (double) d / r.get("unset#" + rep)[1];
          System.out.println("UNIQCAP-RATIO rep=" + rep + " delta(1M)/delta(unset)=" + ratio);
          if (ratio < 0.375 || ratio > 0.625) fails.add("ratio rep" + rep + " " + ratio);
        }
      }
    }
    for (String c : cs) {
      long diff = Math.abs(r.get(c + "#1")[1] - r.get(c + "#2")[1]);
      System.out.println("UNIQCAP-REP c=" + c + " |rep1-rep2|=" + diff);
      if (diff >= MB) fails.add("rep diff " + c + " " + diff);
    }
    if (d10[0] != 10) fails.add("D10 size " + d10[0]);
    if (Math.abs(d10[1]) >= MB) fails.add("D10 |delta| " + d10[1]);
    System.out.println("UNIQCAP-CHECK fails=" + fails.size() + " " + fails);
    System.out.println("UNIQCAP-DONE");
    Assert.assertTrue(fails.toString(), fails.isEmpty());
  }
}
