/*
 * Stage-4 harness, order 47 (unit tier B2, as amended A1-A4):
 * hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.
 *
 * Drives MasterFifoRpcScheduler directly (no RPC server). Each task is a CallRunner subclass built with
 * (null, null) that carries a 1 MiB byte[] payload; the scheduler sees every task as "RegionServerReport"
 * (getCallMethod override, as TestMasterFifoRpcScheduler does). A RSReport handler thread blocks on a gate in
 * run(); a task run on any other thread (CallerRunsPolicy -> the dispatching test thread) counts as inline.
 *
 * Arms run in one JVM in a fixed order: W (discarded warm-up, A3), U0..U5 (B2b). Per arm one line
 * "O47U arm=..." is printed with: accepted, rejected, counter (rsReportQueueSize, the :103 operand), abq
 * (rsReportExecutor queue size, the line-79 occupancy), inline, held (tasks blocked in a handler),
 * retained (payload WeakReferences not cleared after GC), [B bytes of the live class histogram before/after
 * (A2: DiagnosticCommand gcClassHistogram forces a full GC, TLAB-free), Total, MemoryMXBean used (recorded
 * only), retainedAfter / [B after the gate is opened and the counter is back to 0.
 * The test asserts nothing per arm while running; it compares every arm with B2f at the end (so all arms
 * run), prints "O47U-CHECK" lines and fails if any band misses.
 */
package org.apache.hadoop.hbase.ipc;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicInteger;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(SmallTests.TAG)
public class TestMasterFifoRsReportQueueCap {

  static final int N = 100;
  static final int PAYLOAD = 1 << 20;
  static final long ARR = PAYLOAD + 16L; // byte[1 MiB] incl. 16-B array header (64-bit, compressed oops)
  static final long ALLOW = 3L << 20; // A2: +-3 MiB allowance on the [B delta
  static final String HANDLER_PREFIX = "MasterFifoRpcScheduler.RSReport.handler-pool";

  /** One RSReport task carrying a 1 MiB payload. */
  static final class PayloadTask extends CallRunner {
    final byte[] payload;
    final CountDownLatch gate;
    final AtomicInteger inline;
    final AtomicInteger held;

    PayloadTask(CountDownLatch gate, AtomicInteger inline, AtomicInteger held) {
      super(null, null);
      this.payload = new byte[PAYLOAD];
      Arrays.fill(payload, (byte) 7);
      this.gate = gate;
      this.inline = inline;
      this.held = held;
    }

    @Override
    public void run() {
      if (Thread.currentThread().getName().startsWith(HANDLER_PREFIX)) {
        held.incrementAndGet();
        try {
          gate.await();
        } catch (InterruptedException e) {
          Thread.currentThread().interrupt();
        } finally {
          held.decrementAndGet();
        }
      } else {
        inline.incrementAndGet();
      }
    }
  }

  /** Every task is a RegionServerReport (same technique as TestMasterFifoRpcScheduler). */
  static final class TestSched extends MasterFifoRpcScheduler {
    TestSched(Configuration conf, int callHandlerCount, int rsReportHandlerCount) {
      super(conf, callHandlerCount, rsReportHandlerCount);
    }

    @Override
    protected String getCallMethod(final CallRunner task) {
      return "RegionServerReport";
    }
  }

  static final class Arm {
    final String name;
    final Integer key; // null = key unset
    final int hc, hr;
    final int n;
    // B2f predictions (A4 adds nothing here; values as filed)
    final int pAcc, pRej, pCounter, pAbq, pInline, pRetained;

    Arm(String name, Integer key, int hc, int hr, int n, int pAcc, int pRej, int pCounter, int pAbq,
      int pInline, int pRetained) {
      this.name = name;
      this.key = key;
      this.hc = hc;
      this.hr = hr;
      this.n = n;
      this.pAcc = pAcc;
      this.pRej = pRej;
      this.pCounter = pCounter;
      this.pAbq = pAbq;
      this.pInline = pInline;
      this.pRetained = pRetained;
    }
  }

  static final class Reading {
    int accepted, rejected, counter, abq, inline, held, retained, retainedAfter, counterAfter;
    long b0, b1, bAfter, tot0, tot1, totAfter, mx0, mx1;
    int maxQ, rsMaxQ;
  }

  static final MBeanServer MBS = ManagementFactory.getPlatformMBeanServer();

  /** runFinalization + GC twice, then the live class histogram (forces another full GC). [B bytes, Total. */
  static long[] histogram() throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    String h = (String) MBS.invoke(new ObjectName("com.sun.management:type=DiagnosticCommand"),
      "gcClassHistogram", new Object[] { new String[0] }, new String[] { String[].class.getName() });
    return parseHistogram(h);
  }

  /** Returns {[B bytes, Total bytes}; -1 when absent. */
  static long[] parseHistogram(String h) {
    long b = -1, tot = -1;
    for (String line : h.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length == 4 && f[3].equals("[B") && f[0].endsWith(":")) {
        b = Long.parseLong(f[2]);
      } else if (f.length == 3 && f[0].equals("Total")) {
        tot = Long.parseLong(f[2]);
      }
    }
    return new long[] { b, tot };
  }

  static long heapUsed() {
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static int countLive(List<WeakReference<byte[]>> refs) {
    int n = 0;
    for (WeakReference<byte[]> r : refs) {
      if (r.get() != null) {
        n++;
      }
    }
    return n;
  }

  static Object field(Object o, Class<?> c, String name) throws Exception {
    Field f = c.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  /** Creates one task, registers its payload, dispatches it; nothing stays in the caller's frame. */
  static boolean dispatchOne(TestSched s, List<WeakReference<byte[]>> refs, CountDownLatch gate,
    AtomicInteger inline, AtomicInteger held) {
    PayloadTask t = new PayloadTask(gate, inline, held);
    refs.add(new WeakReference<>(t.payload));
    return s.dispatch(t);
  }

  static Reading runArm(Arm a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    if (a.key != null) {
      conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, a.key);
    }
    TestSched s = new TestSched(conf, a.hc, a.hr);
    s.start();
    Reading r = new Reading();
    r.maxQ = (Integer) field(s, FifoRpcScheduler.class, "maxQueueLength");
    r.rsMaxQ = (Integer) field(s, MasterFifoRpcScheduler.class, "rsRsreportMaxQueueLength");
    AtomicInteger counter =
      (AtomicInteger) field(s, MasterFifoRpcScheduler.class, "rsReportQueueSize");
    CountDownLatch gate = new CountDownLatch(1);
    AtomicInteger inline = new AtomicInteger();
    AtomicInteger held = new AtomicInteger();
    List<WeakReference<byte[]>> refs = new ArrayList<>(a.n);

    long[] h0 = histogram();
    r.b0 = h0[0];
    r.tot0 = h0[1];
    r.mx0 = heapUsed();

    for (int i = 0; i < a.n; i++) {
      if (dispatchOne(s, refs, gate, inline, held)) {
        r.accepted++;
      } else {
        r.rejected++;
      }
    }
    Thread.sleep(500);
    ThreadPoolExecutor rsExec =
      (ThreadPoolExecutor) field(s, MasterFifoRpcScheduler.class, "rsReportExecutor");
    r.counter = counter.get();
    r.abq = rsExec.getQueue().size();
    r.inline = inline.get();
    r.held = held.get();
    long[] h1 = histogram();
    r.b1 = h1[0];
    r.tot1 = h1[1];
    r.mx1 = heapUsed();
    r.retained = countLive(refs);

    gate.countDown();
    long t0 = System.currentTimeMillis();
    while (counter.get() != 0 && System.currentTimeMillis() - t0 < 10_000) {
      Thread.sleep(50);
    }
    r.counterAfter = counter.get();
    long[] h2 = histogram();
    r.bAfter = h2[0];
    r.totAfter = h2[1];
    r.retainedAfter = countLive(refs);
    s.stop();
    System.out.println(String.format(
      "O47U arm=%s key=%s hc=%d hr=%d n=%d maxQueueLength=%d rsRsreportMaxQueueLength=%d accepted=%d"
        + " rejected=%d counter=%d abq=%d inline=%d held=%d retained=%d bB0=%d bB1=%d dB=%d tot0=%d"
        + " dTot=%d mxDelta=%d retainedAfter=%d counterAfter=%d bAfter=%d dBAfter=%d",
      a.name, a.key == null ? "unset" : a.key.toString(), a.hc, a.hr, a.n, r.maxQ, r.rsMaxQ,
      r.accepted, r.rejected, r.counter, r.abq, r.inline, r.held, r.retained, r.b0, r.b1,
      r.b1 - r.b0, r.tot0, r.tot1 - r.tot0, r.mx1 - r.mx0, r.retainedAfter, r.counterAfter,
      r.bAfter, r.bAfter - r.b0));
    System.out.flush();
    return r;
  }

  static List<String> check(Arm a, Reading r) {
    List<String> fails = new ArrayList<>();
    if (r.accepted != a.pAcc) fails.add("accepted " + r.accepted + " != " + a.pAcc);
    if (r.rejected != a.pRej) fails.add("rejected " + r.rejected + " != " + a.pRej);
    if (r.counter != a.pCounter) fails.add("counter " + r.counter + " != " + a.pCounter);
    if (r.abq != a.pAbq) fails.add("abq " + r.abq + " != " + a.pAbq);
    if (r.inline != a.pInline) fails.add("inline " + r.inline + " != " + a.pInline);
    if (r.retained != a.pRetained) fails.add("retained " + r.retained + " != " + a.pRetained);
    long exp = a.pRetained * ARR;
    long dB = r.b1 - r.b0;
    if (r.b0 < 0 || r.b1 < 0 || Math.abs(dB - exp) > ALLOW) {
      fails.add("dB " + dB + " not in " + exp + " +- " + ALLOW);
    }
    if (r.retainedAfter != 0) fails.add("retainedAfter " + r.retainedAfter + " != 0");
    return fails;
  }

  @Test
  public void testRsReportQueueCap() throws Exception {
    Arm warm = new Arm("W", null, 3, 1, 15, 15, 0, 11, 10, 4, 11);
    Arm[] arms = new Arm[] { new Arm("U0", null, 3, 1, N, 100, 0, 11, 10, 89, 11),
      new Arm("U1", 20, 3, 1, N, 20, 80, 20, 19, 0, 20),
      new Arm("U2", 50, 3, 1, N, 50, 50, 50, 49, 0, 50),
      new Arm("U3", 80, 3, 1, N, 80, 20, 80, 79, 0, 80),
      new Arm("U4", 200, 3, 1, N, 100, 0, 100, 99, 0, 100),
      new Arm("U5", null, 1, 3, N, 10, 90, 10, 7, 0, 10) };
    if ("instcheck".equals(System.getenv("O47_MODE"))) {
      // pre-freeze instrument check (not a claim reading): two small arms that exercise inline runs and rejections
      arms = new Arm[] { new Arm("IU0", null, 3, 1, 14, 14, 0, 11, 10, 3, 11),
        new Arm("IU1", 5, 3, 1, 10, 5, 5, 5, 4, 0, 5) };
    }
    System.out.println("O47U-JVM mode=" + System.getenv("O47_MODE") + " maxHeap=" + Runtime.getRuntime().maxMemory() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName())
        .reduce((x, y) -> x + "," + y).orElse("?")
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
    runArm(warm); // discarded (A3)
    System.out.println("O47U-WARMUP-DONE (line arm=W is discarded)");
    int nFail = 0;
    List<Reading> rs = new ArrayList<>();
    for (Arm a : arms) {
      rs.add(runArm(a));
    }
    for (int i = 0; i < arms.length; i++) {
      List<String> f = check(arms[i], rs.get(i));
      System.out.println("O47U-CHECK arm=" + arms[i].name + " " + (f.isEmpty() ? "PASS" : "FAIL " + f));
      nFail += f.size();
    }
    System.out.flush();
    assertTrue(nFail == 0, "bands missed: " + nFail);
  }
}
