/*
 * Stage-4 probe, order 53: hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.
 * Unit tier B2 as amended (A1-A4, 2026-12-08). Not upstream code. One @Test so the arms run in a fixed order.
 * Adapted from the order-51 probe (TestCallQueueHardLimitBound).
 *
 * Executor (B2c as filed): new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, "fifo", L, null, conf, null) with
 * conf = HBaseConfiguration.create() + hbase.ipc.server.callqueue.handler.factor 0.1 (-> 1 queue) + the key L when
 * L != -1; never started: no handler, empty fast-path stack, so every dispatch() goes through
 * BalancedQueueRpcExecutor.dispatch (soft check, then offer) and nothing drains.
 *
 * Each call is a CallRunner subclass whose RpcCall is a java.lang.reflect.Proxy stub (no Mockito: Mockito keeps
 * invocation records reachable) holding the payload byte[] of S bytes, as a real ServerCall holds its request frame;
 * getSize() returns S. Rejected calls are dropped at once. Heap is read with jcmd GC.class_histogram (live objects
 * after a full GC; runFinalization + System.gc twice before) of this JVM, Total line. A discarded warm-up arm W runs
 * first; every baseline is taken after it.
 *
 * Mode: env O53_MODE=instcheck -> big payload S = 64 KiB and 2 race repeats (pre-freeze instrument check); otherwise
 * S = 1 MiB (1048576 B) and 20 race repeats. Small payload (resize, race) 1 KiB in both modes. Every reading is
 * printed as one "O53-..." line; the frozen bands are applied by analyze_unit.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.EnvironmentEdgeManager;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestCallQueueLengthCap {

  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final boolean INSTCHECK = "instcheck".equals(System.getenv("O53_MODE"));
  static final int SBIG = INSTCHECK ? 64 * 1024 : 1 << 20;
  static final int SSMALL = 1024;
  static final int RACE_REPEATS = INSTCHECK ? 2 : 20;

  /** RpcCall stub that holds the request payload, like ServerCall holds its frame. */
  static RpcCall stubCall(final byte[] payload) {
    final long recv = EnvironmentEdgeManager.currentTime();
    InvocationHandler h = new InvocationHandler() {
      @SuppressWarnings("unused")
      final byte[] held = payload;

      @Override
      public Object invoke(Object proxy, java.lang.reflect.Method m, Object[] args) {
        switch (m.getName()) {
          case "getReceiveTime":
            return recv;
          case "getSize":
            return (long) held.length;
          case "getPriority":
            return HConstants.NORMAL_QOS;
          case "getDeadline":
            return Long.MAX_VALUE;
          case "getTimeout":
          case "getRemotePort":
            return 0;
          case "getStartTime":
          case "disconnectSince":
            return -1L;
          case "hashCode":
            return System.identityHashCode(proxy);
          case "equals":
            return proxy == args[0];
          case "toString":
          case "toShortString":
            return "O53StubCall(" + held.length + ")";
          default:
            Class<?> rt = m.getReturnType();
            if (rt == boolean.class) {
              return false;
            }
            if (rt == int.class) {
              return 0;
            }
            if (rt == long.class) {
              return 0L;
            }
            return null;
        }
      }
    };
    return (RpcCall) Proxy.newProxyInstance(RpcCall.class.getClassLoader(),
      new Class<?>[] { RpcCall.class }, h);
  }

  /** CallRunner that never runs (no RpcServer: the ctor adds no call size). */
  static final class ProbeCall extends CallRunner {
    ProbeCall(byte[] payload) {
      super(null, stubCall(payload));
    }

    @Override
    public void run() {
    }

    @Override
    public void drop() {
    }
  }

  static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  /** Live-heap histogram of this JVM: returns the Total bytes (-1 if the Total line is missing). */
  static long histo(String label) throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    Process p = new ProcessBuilder(JCMD, Long.toString(pid()), "GC.class_histogram")
      .redirectErrorStream(true).start();
    long total = -1;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length == 3 && f[0].equals("Total")) {
          total = Long.parseLong(f[2]);
        }
      }
    }
    p.waitFor(60, TimeUnit.SECONDS);
    System.out.println("O53-HISTO label=" + label + " total=" + total);
    return total;
  }

  static Configuration conf(int l) {
    Configuration c = HBaseConfiguration.create();
    c.setFloat(RpcExecutor.CALL_QUEUE_HANDLER_FACTOR_CONF_KEY, 0.1f);
    if (l != -1) {
      c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, l);
    }
    return c;
  }

  static FastPathBalancedQueueRpcExecutor exec(Configuration c) {
    return new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10,
      RpcExecutor.CALL_QUEUE_TYPE_FIFO_CONF_VALUE,
      c.getInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, -1), null, c, null);
  }

  static long queuedBytes(RpcExecutor e) {
    long s = 0;
    for (Map.Entry<String, Long> x : e.getCallQueueSizeSummary().entrySet()) {
      s += x.getValue();
    }
    return s;
  }

  static int hard(RpcExecutor e) {
    BlockingQueue<CallRunner> q = e.getQueues().get(0);
    return q.size() + q.remainingCapacity();
  }

  static String state(RpcExecutor e) {
    return "queues=" + e.getQueues().size() + " queueClass="
      + e.getQueues().get(0).getClass().getSimpleName() + " soft=" + e.currentQueueLimit
      + " queueHardLimit=" + e.queueHardLimit + " hard=" + hard(e) + " qsize="
      + e.getQueues().get(0).size() + " bytes=" + queuedBytes(e);
  }

  /**
   * One arm: fresh conf + executor with ctor value L (-1 = key unset); then a script of steps: "f<n>" = n dispatch()
   * calls of an S-byte call, "r<v>" = set the key to v on the arm's conf and resizeQueues(conf). Prints one STEP line
   * per step and one ARM line with the heap delta (histogram Total after - before; before = fresh executor, empty).
   */
  static void arm(String tag, int l, int s, String... steps) throws Exception {
    Configuration c = conf(l);
    FastPathBalancedQueueRpcExecutor e = exec(c);
    System.out.println("O53-ARMSTART arm=" + tag + " L=" + l + " S=" + s + " name=" + e.getName() + " "
      + state(e));
    long h0 = histo(tag + "-before");
    int totalAccepted = 0;
    for (String st : steps) {
      char k = st.charAt(0);
      int v = Integer.parseInt(st.substring(1));
      if (k == 'r') {
        int before = e.currentQueueLimit;
        c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, v);
        e.resizeQueues(c);
        System.out.println("O53-STEP arm=" + tag + " step=" + st + " requested=" + v + " softBefore="
          + before + " " + state(e));
      } else {
        int ok = 0;
        for (int i = 0; i < v; i++) {
          if (e.dispatch(new ProbeCall(new byte[s]))) {
            ok++;
          }
        }
        totalAccepted += ok;
        System.out.println("O53-STEP arm=" + tag + " step=" + st + " n=" + v + " accepted=" + ok + " "
          + state(e));
      }
    }
    long qb = queuedBytes(e);
    int qs = e.getQueues().get(0).size();
    long h1 = histo(tag + "-after");
    System.out.println("O53-ARM arm=" + tag + " L=" + l + " S=" + s + " accepted=" + totalAccepted + " "
      + state(e) + " heapBefore=" + h0 + " heapAfter=" + h1 + " dHeap="
      + ((h0 < 0 || h1 < 0) ? "NA" : Long.toString(h1 - h0)) + " qsizeAtEnd=" + qs
      + " bytesAtEnd=" + qb);
    e.getQueues().get(0).clear();
  }

  /** Concurrency step: 16 dispatcher threads released together, 200 dispatches each; fresh executor per repeat. */
  static void race(String tag, int l) throws Exception {
    final int threads = 16, per = 200;
    int maxQ = -1, minQ = Integer.MAX_VALUE;
    StringBuilder acc = new StringBuilder();
    int soft = -1, hd = -1;
    for (int rep = 1; rep <= RACE_REPEATS; rep++) {
      final FastPathBalancedQueueRpcExecutor e = exec(conf(l));
      soft = e.currentQueueLimit;
      hd = hard(e);
      final AtomicInteger a = new AtomicInteger();
      final CountDownLatch go = new CountDownLatch(1);
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        Thread th = new Thread(() -> {
          try {
            go.await();
          } catch (InterruptedException ie) {
            throw new RuntimeException(ie);
          }
          for (int i = 0; i < per; i++) {
            if (e.dispatch(new ProbeCall(new byte[SSMALL]))) {
              a.incrementAndGet();
            }
          }
        }, "o53-d" + t);
        ts.add(th);
        th.start();
      }
      go.countDown();
      for (Thread th : ts) {
        th.join();
      }
      int qs = e.getQueues().get(0).size();
      maxQ = Math.max(maxQ, qs);
      minQ = Math.min(minQ, qs);
      acc.append(rep == 1 ? "" : ",").append(qs);
      System.out.println("O53-RACE arm=" + tag + " rep=" + rep + " T=" + threads + " D=" + (threads * per)
        + " accepted=" + a.get() + " qsize=" + qs + " soft=" + soft + " hard=" + hd);
    }
    System.out.println("O53-RACESUM arm=" + tag + " L=" + l + " soft=" + soft + " hard=" + hd + " repeats="
      + RACE_REPEATS + " minQsize=" + minQ + " maxQsize=" + maxQ + " qsizes=[" + acc + "]");
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O53-JVM pid=" + pid() + " mode=" + (INSTCHECK ? "instcheck" : "full") + " SBIG="
      + SBIG + " SSMALL=" + SSMALL + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((x, y) -> x + "," + y).orElse("?"));
    long t0 = System.currentTimeMillis();
    arm("W", -1, SBIG, "f1000"); // discarded warm-up arm
    int[] ls = { -1, 5, 100, 250, 400 };
    for (int l : ls) {
      arm("sweep" + l, l, SBIG, "f1000");
    }
    arm("R5", 5, SSMALL, "f50", "r200", "f400", "r300", "f400");
    arm("R400", 400, SSMALL, "r300", "f600");
    race("conc", 5);
    arm("control", 100000, SBIG, "f300");
    System.out.println("O53-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
