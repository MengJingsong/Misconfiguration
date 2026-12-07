/*
 * Stage-4 harness (order 60, 2026-12-05): unit tier B2 + amendments A1-A4 of
 * yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous.
 * Copied into hadoop-yarn-server-common/src/test/java/org/apache/hadoop/yarn/server/ of the per-run source copy only.
 * One surefire JVM per method (unit-run.sh runs -Dtest=TestContainerAllocationHistoryCap#<method>).
 */
package org.apache.hadoop.yarn.server;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Queue;

import javax.management.MBeanServer;
import javax.management.ObjectName;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.yarn.api.records.ApplicationAttemptId;
import org.apache.hadoop.yarn.api.records.ApplicationId;
import org.apache.hadoop.yarn.api.records.Container;
import org.apache.hadoop.yarn.api.records.ContainerId;
import org.apache.hadoop.yarn.api.records.ExecutionType;
import org.apache.hadoop.yarn.api.records.NodeId;
import org.apache.hadoop.yarn.api.records.Priority;
import org.apache.hadoop.yarn.api.records.Resource;
import org.apache.hadoop.yarn.api.records.ResourceRequest;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.server.scheduler.ResourceRequestSet;
import org.apache.hadoop.yarn.server.scheduler.ResourceRequestSetKey;
import org.junit.Test;

public class TestContainerAllocationHistoryCap {

  private static final String[] CLASSES = {
      "java.util.AbstractMap$SimpleEntry", "java.util.LinkedList$Node", "java.lang.Long"};

  /** Histogram reading: counts of CLASSES[0..2], bytes of CLASSES[0..2], Total bytes. */
  static final class Reading {
    long[] count = new long[CLASSES.length];
    long[] bytes = new long[CLASSES.length];
    long total;
    long used;
  }

  private static void settle() {
    for (int i = 0; i < 3; i++) {
      System.gc();
      System.runFinalization();
    }
  }

  private static String histogram() throws Exception {
    MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();
    return (String) mbs.invoke(new ObjectName("com.sun.management:type=DiagnosticCommand"),
        "gcClassHistogram", new Object[] {new String[0]},
        new String[] {String[].class.getName()});
  }

  private static Reading read(String label) throws Exception {
    settle();
    String h = histogram();
    Reading r = new Reading();
    for (String line : h.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length >= 3 && f[0].equals("Total")) {
        r.total = Long.parseLong(f[2]);
      } else if (f.length >= 4 && f[0].endsWith(":")) {
        for (int k = 0; k < CLASSES.length; k++) {
          if (f[3].equals(CLASSES[k])) {
            r.count[k] = Long.parseLong(f[1]);
            r.bytes[k] = Long.parseLong(f[2]);
          }
        }
      }
    }
    settle();
    r.used = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    System.out.println("CAH-READ," + label + ",SimpleEntry=" + r.count[0] + "/" + r.bytes[0]
        + ",Node=" + r.count[1] + "/" + r.bytes[1] + ",Long=" + r.count[2] + "/" + r.bytes[2]
        + ",total=" + r.total + ",used=" + r.used);
    return r;
  }

  private static void jvmLine() {
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      gc.append(gc.length() == 0 ? "" : "+").append(b.getName());
    }
    System.out.println("CAH-JVM,maxMemory=" + Runtime.getRuntime().maxMemory() + ",gc=" + gc
        + ",java=" + System.getProperty("java.version") + ",pid="
        + ManagementFactory.getRuntimeMXBean().getName());
  }

  private static ResourceRequestSetKey key() {
    return new ResourceRequestSetKey(0L, Priority.newInstance(1),
        Resource.newInstance(1024, 1), ExecutionType.GUARANTEED);
  }

  private static Container container() {
    ApplicationAttemptId att = ApplicationAttemptId.newInstance(ApplicationId.newInstance(1L, 1), 1);
    return Container.newInstance(ContainerId.newContainerId(att, 2), NodeId.newInstance("h", 1),
        "h:1", Resource.newInstance(1024, 1), Priority.newInstance(1), null);
  }

  @SuppressWarnings("unchecked")
  private static Queue<Map.Entry<Long, Long>> queue(ContainerAllocationHistory h) throws Exception {
    Field f = ContainerAllocationHistory.class.getDeclaredField("relaxableG");
    f.setAccessible(true);
    return (Queue<Map.Entry<Long, Long>>) f.get(h);
  }

  private static int knob(ContainerAllocationHistory h) throws Exception {
    Field f = ContainerAllocationHistory.class.getDeclaredField("maxEntryCount");
    f.setAccessible(true);
    return f.getInt(h);
  }

  /**
   * One arm: max = knob value set on the Configuration (null = not set), n calls,
   * relaxable or not. Prints CAH lines; no assertions (the conclusions table decides).
   */
  private void arm(String name, Integer max, int n, boolean relaxable) throws Exception {
    jvmLine();
    Configuration conf = new Configuration();
    if (max != null) {
      conf.setInt(YarnConfiguration.FEDERATION_ALLOCATION_HISTORY_MAX_ENTRY, max);
    }
    // Default check: a history from an unset YarnConfiguration reads 100.
    System.out.println("CAH-DEFAULT,key=" + YarnConfiguration.FEDERATION_ALLOCATION_HISTORY_MAX_ENTRY
        + ",unsetReads=" + knob(new ContainerAllocationHistory(new YarnConfiguration())));

    ResourceRequestSet set;
    if (relaxable) {
      set = new ResourceRequestSet(key());
    } else {
      // A9 (runbook defect 1): ResourceRequest.newInstance sets allocationRequestId -1, so the set key is built from
      // the ask itself, as AMRMClientRelayer.addNewAsks does.
      ResourceRequest rr = ResourceRequest.newInstance(Priority.newInstance(1), ResourceRequest.ANY,
          Resource.newInstance(1024, 1), 1, false);
      set = new ResourceRequestSet(new ResourceRequestSetKey(rr));
      set.addAndOverrideRR(rr);
    }
    Container c = container();

    // Warm-up on a throw-away history (loads classes and the eviction path).
    Configuration wconf = new Configuration();
    wconf.setInt(YarnConfiguration.FEDERATION_ALLOCATION_HISTORY_MAX_ENTRY, 100);
    ContainerAllocationHistory warm = new ContainerAllocationHistory(wconf);
    ResourceRequestSet wset = new ResourceRequestSet(key());
    for (int i = 0; i < 2000; i++) {
      warm.addAllocationEntry(c, wset, System.nanoTime(), 1000L + i);
    }
    warm = null;
    wset = null;

    ContainerAllocationHistory h = new ContainerAllocationHistory(conf);
    Queue<Map.Entry<Long, Long>> q = queue(h);
    int k = knob(h);
    System.out.println("CAH-BEGIN," + name + ",maxSet=" + max + ",maxRead=" + k + ",N=" + n
        + ",relaxable=" + set.isANYRelaxable());
    read(name + "-settle");
    Reading before = read(name + "-before");

    long sampleEvery = Math.max(1, (max != null && max > 0 && max != Integer.MAX_VALUE) ? max / 10
        : n / 10);
    long maxSeen = 0;
    List<String> samples = new ArrayList<>();
    long t0 = System.nanoTime();
    for (int i = 0; i < n; i++) {
      h.addAllocationEntry(c, set, System.nanoTime(), 1000L + i);
      int s = q.size();
      if (s > maxSeen) {
        maxSeen = s;
      }
      if ((i + 1) % sampleEvery == 0 || i == n - 1) {
        samples.add((i + 1) + ":" + s);
      }
    }
    long insertMs = (System.nanoTime() - t0) / 1000000L;
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < samples.size(); i++) {
      sb.append(i == 0 ? "" : " ").append(samples.get(i));
      if (sb.length() > 2000) {
        System.out.println("CAH-SAMPLES," + name + "," + sb);
        sb.setLength(0);
      }
    }
    if (sb.length() > 0) {
      System.out.println("CAH-SAMPLES," + name + "," + sb);
    }

    Reading after = read(name + "-after");
    int size = q.size();
    Long head = size > 0 ? q.peek().getValue() : null;
    Long tail = null;
    if (size > 0) {
      for (Map.Entry<Long, Long> e : q) {
        tail = e.getValue();
      }
    }
    long d = after.total - before.total;
    long du = after.used - before.used;
    System.out.println("CAH," + name + ",maxRead=" + k + ",N=" + n + ",size=" + size
        + ",maxSeen=" + maxSeen + ",headLatency=" + head + ",tailLatency=" + tail
        + ",dSimpleEntry=" + (after.count[0] - before.count[0])
        + ",dNode=" + (after.count[1] - before.count[1])
        + ",dLong=" + (after.count[2] - before.count[2])
        + ",dBytesSENode=" + (after.bytes[0] + after.bytes[1] - before.bytes[0] - before.bytes[1])
        + ",D=" + d + ",Du=" + du + ",b=" + (size > 0 ? (double) d / size : Double.NaN)
        + ",insertMs=" + insertMs);
    // Keep h reachable until after the reading.
    System.out.println("CAH-END," + name + ",holdSize=" + queue(h).size());
  }

  @Test public void testMax0() throws Exception { arm("max0", 0, 1000, true); }
  @Test public void testMax100() throws Exception { arm("max100", 100, 1000, true); }
  @Test public void testMax10000() throws Exception { arm("max10000", 10000, 20000, true); }
  @Test public void testMax1000000Below() throws Exception {
    arm("max1000000below", 1000000, 500000, true);
  }
  @Test public void testMax1000000() throws Exception { arm("max1000000", 1000000, 2000000, true); }
  @Test public void testUncapped() throws Exception {
    arm("uncapped", Integer.MAX_VALUE, 2000000, true);
  }
  @Test public void testNonRelaxable() throws Exception { arm("nonrelaxable", 100, 1000, false); }
}
