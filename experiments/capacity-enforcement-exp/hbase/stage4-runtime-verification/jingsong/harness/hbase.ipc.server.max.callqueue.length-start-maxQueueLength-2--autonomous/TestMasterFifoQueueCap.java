/*
 * Stage-4 probe, order 46: hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.
 * Unit tier B2 (U1, U2, U0) as amended (A1-A3). Not upstream code. One ordered @Test so the arms run in a fixed order:
 *   W    discarded warm-up arm (the U1 workload at L=10); every baseline is taken after it (A2);
 *   U1   MasterFifoRpcScheduler(conf, callHandlerCount=1, rsReportHandlerCount=1), the one general handler blocked on a
 *        latch, N=100 sequential dispatches of "Other" tasks that each hold a 1 MiB payload, for L in
 *        {default (key unset -> 1 x 10 = 10), 1, 5, 20, 60, 200}; live heap = jcmd GC.class_histogram Total (after
 *        runFinalization + GC twice) at base (after start, before the first dispatch), hold (+500 ms) and release;
 *   U2   MasterFifoRpcScheduler(conf, 4, 1): a dispatcher thread dispatches 30 "RegionServerReport" tasks (blocking on
 *        the latch) with the key unset (general cap 40, report queue capacity 10), then with L=5;
 *   U0   L=0: start() must throw IllegalArgumentException (recorded only, A3).
 * Tasks are anonymous CallRunner subclasses built with new CallRunner(null, null) (package-private constructor; the null
 * server skips addCallSize, CallRunner.java:68) carrying a method name; Sched overrides getCallMethod to read it. No
 * Mockito (A2: a mock keeps its invocations reachable). The test keeps no reference to any task.
 * Every reading is printed as one "O46-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(SmallTests.TAG)
public class TestMasterFifoQueueCap {

  static final int MIB = 1 << 20;
  static final int N = 100;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";

  static final RpcScheduler.Context CONTEXT = new RpcScheduler.Context() {
    @Override
    public InetSocketAddress getListenerAddress() {
      return InetSocketAddress.createUnresolved("127.0.0.1", 1000);
    }
  };

  /** A task with a method name; holds a payload (as a ServerCall holds its request frame) and blocks on the gate. */
  abstract static class NamedTask extends CallRunner {
    NamedTask() {
      super(null, null);
    }

    abstract String method();
  }

  static CallRunner task(final CountDownLatch gate, final int size, final String method) {
    return new NamedTask() {
      @SuppressWarnings("unused")
      final byte[] payload = new byte[size];

      @Override
      String method() {
        return method;
      }

      @Override
      public void run() {
        try {
          gate.await();
        } catch (InterruptedException e) {
          Thread.currentThread().interrupt();
        }
      }
    };
  }

  /** The scheduler under test; only getCallMethod is overridden (to read the task's method name). */
  static class Sched extends MasterFifoRpcScheduler {
    Sched(Configuration conf, int callHandlerCount, int rsReportHandlerCount) {
      super(conf, callHandlerCount, rsReportHandlerCount);
    }

    @Override
    protected String getCallMethod(CallRunner task) {
      return task instanceof NamedTask ? ((NamedTask) task).method() : null;
    }
  }

  static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  /** Live-heap histogram of this JVM after finalization + GC: returns {Total bytes, [B bytes}. */
  static long[] histo(String label) throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    Process p = new ProcessBuilder(JCMD, Long.toString(pid()), "GC.class_histogram")
      .redirectErrorStream(true).start();
    long total = -1, bytesB = -1;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length == 3 && f[0].equals("Total")) {
          total = Long.parseLong(f[2]);
        } else if (f.length == 4 && f[3].equals("[B")) {
          bytesB = Long.parseLong(f[2]);
        }
      }
    }
    p.waitFor(60, TimeUnit.SECONDS);
    System.out.println("O46-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

  static Configuration conf(int maxLen) {
    Configuration conf = HBaseConfiguration.create();
    if (maxLen >= 0) {
      conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, maxLen);
    }
    return conf;
  }

  static Object field(Object o, String name) throws Exception {
    Field f = MasterFifoRpcScheduler.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  /** One U1 arm (also the warm-up W). maxLen < 0 means the key is left unset (default). */
  static void armU1(String tag, int maxLen) throws Exception {
    String name = maxLen < 0 ? "default" : Integer.toString(maxLen);
    Sched s = new Sched(conf(maxLen), 1, 1);
    s.init(CONTEXT);
    s.start();
    CountDownLatch gate = new CountDownLatch(1);
    long[] base = histo(tag + "-L" + name + "-base");
    int acc = 0, rej = 0;
    for (int i = 0; i < N; i++) {
      if (s.dispatch(task(gate, MIB, "Other"))) {
        acc++;
      } else {
        rej++;
      }
    }
    Thread.sleep(500); // let the handler pick up its first task
    int qs = s.queueSize.get(), eq = s.executor.getQueue().size(), act = s.executor.getActiveCount();
    long[] hold = histo(tag + "-L" + name + "-hold");
    gate.countDown();
    long t0 = System.currentTimeMillis();
    while (s.queueSize.get() > 0 && System.currentTimeMillis() - t0 < 30000) {
      Thread.sleep(50);
    }
    int qsRel = s.queueSize.get();
    long[] rel = histo(tag + "-L" + name + "-release");
    System.out.println("O46-" + tag + " L=" + name + " maxQueueLength=" + s.maxQueueLength + " handlers=1"
      + " offered=" + N + " accepted=" + acc + " rejected=" + rej + " queueSize=" + qs + " execQueue=" + eq
      + " active=" + act + " payloadHeldB=" + ((long) acc * MIB) + " heldB=" + (hold[0] - base[0])
      + " heldBytesB=" + (hold[1] - base[1]) + " queueSizeAfterRelease=" + qsRel + " releasedB=" + (rel[0] - base[0])
      + " releasedBytesB=" + (rel[1] - base[1]));
    s.stop();
  }

  /** U2: 30 RegionServerReport dispatches from one dispatcher thread; sampled after 2 s, then released. */
  static void armU2(int maxLen) throws Exception {
    String name = maxLen < 0 ? "default" : Integer.toString(maxLen);
    final Sched s = new Sched(conf(maxLen), 4, 1);
    s.init(CONTEXT);
    s.start();
    final CountDownLatch gate = new CountDownLatch(1);
    final AtomicInteger returned = new AtomicInteger(), accepted = new AtomicInteger(), rejected = new AtomicInteger();
    Thread d = new Thread(() -> {
      for (int i = 0; i < 30; i++) {
        if (s.dispatch(task(gate, 1024, "RegionServerReport"))) {
          accepted.incrementAndGet();
        } else {
          rejected.incrementAndGet();
        }
        returned.incrementAndGet();
      }
    }, "o46-u2-dispatcher");
    d.start();
    Thread.sleep(2000);
    int ret = returned.get(), acc = accepted.get(), rej = rejected.get();
    Thread.State st = d.getState();
    boolean callerRuns = false;
    StringBuilder top = new StringBuilder();
    StackTraceElement[] stack = d.getStackTrace();
    for (int i = 0; i < stack.length; i++) {
      String f = stack[i].getClassName() + "." + stack[i].getMethodName();
      if (f.contains("CallerRunsPolicy.rejectedExecution")) {
        callerRuns = true;
      }
      if (i < 8) {
        top.append(i == 0 ? "" : "<").append(f.replaceAll(".*\\.([^.]+\\.[^.]+)$", "$1"));
      }
    }
    int rsq = ((AtomicInteger) field(s, "rsReportQueueSize")).get();
    int rsQueue = ((ThreadPoolExecutor) field(s, "rsReportExecutor")).getQueue().size();
    int rsMax = (Integer) field(s, "rsRsreportMaxQueueLength");
    gate.countDown();
    d.join(30000);
    System.out.println("O46-U2 L=" + name + " maxQueueLength=" + s.maxQueueLength + " rsReportMaxQueueLength=" + rsMax
      + " sampledReturned=" + ret + " sampledAccepted=" + acc + " sampledRejected=" + rej + " dispatcherState=" + st
      + " callerRunsInStack=" + callerRuns + " rsReportQueueSize=" + rsq + " rsReportQueue=" + rsQueue
      + " finalReturned=" + returned.get() + " finalAccepted=" + accepted.get() + " finalRejected=" + rejected.get()
      + " generalQueueSize=" + s.queueSize.get() + " stackTop=" + top);
    s.stop();
  }

  static void armU0() {
    Sched s = new Sched(conf(0), 1, 1);
    s.init(CONTEXT);
    String outcome;
    try {
      s.start();
      outcome = "started";
      s.stop();
    } catch (Throwable t) {
      outcome = "threw " + t.getClass().getName() + ": " + t.getMessage();
    }
    System.out.println("O46-U0 L=0 start=" + outcome.replace('\n', ' ').replace(' ', '_'));
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O46-JVM pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_') + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName().replace(' ', '_'))
        .reduce((a, b) -> a + "," + b).orElse("?"));
    long t0 = System.currentTimeMillis();
    armU1("W", 10); // discarded warm-up arm
    for (int l : new int[] { -1, 1, 5, 20, 60, 200 }) {
      armU1("U1", l);
    }
    armU2(-1);
    armU2(5);
    armU0();
    System.out.println("O46-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
