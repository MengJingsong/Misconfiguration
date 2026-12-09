/*
 * Stage-4 probe, order 51: DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.
 * Unit tier B2 as amended (A1-A5, 2026-12-08). Not upstream code. One ordered @Test so the arms run in a fixed order.
 *
 * Executor: FastPathBalancedQueueRpcExecutor("default.FPBQ", 10 handlers, maxQueueLength, priority null, default conf
 * (handler factor 0.1 -> 1 queue, fifo LinkedBlockingQueue), abortable null), never started: no handler, empty
 * fast-path stack, so every dispatch() goes through BalancedQueueRpcExecutor.dispatch (soft check, then offer).
 * H is read by reflection from RpcExecutor.DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT (never inlined into this class), so
 * the same class serves the shipped build (H = 250: arms W, U1-U6) and the patched build (H = 500: arms W, U7a-U7d).
 *
 * Each call is a CallRunner subclass whose RpcCall is a java.lang.reflect.Proxy stub (no Mockito: Mockito keeps
 * invocation records reachable) holding the payload byte[] (S bytes), as a real ServerCall holds its request frame;
 * getSize() returns S. Rejected calls are dropped at once. Heap is read with jcmd GC.class_histogram (live objects
 * after a full GC; runFinalization + System.gc twice before) of this JVM, Total line. A discarded warm-up arm W runs
 * first; every baseline is taken after it.
 *
 * Mode: env O51_MODE=instcheck -> S = 1024 B and 2 race repeats (pre-freeze instrument check); otherwise S = 131072 B
 * and 20 race repeats. Every reading is printed as one "O51-..." line; the frozen bands are applied by
 * analyze_unit.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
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
public class TestCallQueueHardLimitBound {

  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final boolean INSTCHECK = "instcheck".equals(System.getenv("O51_MODE"));
  static final int S = INSTCHECK ? 1024 : 128 * 1024;
  static final int RACE_REPEATS = INSTCHECK ? 2 : 20;

  static int hardConstant() throws Exception {
    Field f = RpcExecutor.class.getDeclaredField("DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT");
    f.setAccessible(true);
    return f.getInt(null);
  }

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
            return "O51StubCall(" + held.length + ")";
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

  static CallRunner newCall() {
    return new ProbeCall(new byte[S]);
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
    System.out.println("O51-HISTO label=" + label + " total=" + total);
    return total;
  }

  static FastPathBalancedQueueRpcExecutor exec(int maxQueueLength) {
    Configuration conf = HBaseConfiguration.create(); // handler factor 0.1 (default)
    return new FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, maxQueueLength, null, conf,
      null);
  }

  /** online soft-limit change through the method under test (as SimpleRpcScheduler.onConfigurationChange). */
  static void resize(String tag, RpcExecutor e, int v) {
    Configuration c = HBaseConfiguration.create();
    c.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, v);
    int before = e.currentQueueLimit;
    e.resizeQueues(c);
    System.out.println("O51-RESIZE arm=" + tag + " requested=" + v + " softBefore=" + before
      + " softAfter=" + e.currentQueueLimit + " queueHardLimit=" + e.queueHardLimit);
  }

  static int flood(RpcExecutor e, int n) {
    int ok = 0;
    for (int i = 0; i < n; i++) {
      if (e.dispatch(newCall())) {
        ok++;
      }
    }
    return ok;
  }

  static long queuedBytes(RpcExecutor e) {
    long s = 0;
    for (Map.Entry<String, Long> x : e.getCallQueueSizeSummary().entrySet()) {
      s += x.getValue();
    }
    return s;
  }

  static int capacity(RpcExecutor e) {
    BlockingQueue<CallRunner> q = e.getQueues().get(0);
    return q.size() + q.remainingCapacity();
  }

  static String state(RpcExecutor e) {
    return "numQueues=" + e.getQueues().size() + " queueClass="
      + e.getQueues().get(0).getClass().getSimpleName() + " soft=" + e.currentQueueLimit
      + " queueHardLimit=" + e.queueHardLimit + " capacity=" + capacity(e) + " queueLen="
      + e.getQueueLength() + " queuedBytes=" + queuedBytes(e);
  }

  /**
   * One arm: fresh executor with ctor soft limit L; then a script of steps: "f<n>" flood n dispatches, "r<v>" online
   * resize to v, "o<n>" n direct offers on queue 0 (bypasses the soft check). Prints one STEP line per step and one
   * ARM line with the heap delta (histogram Total after - before; before = fresh executor, nothing queued).
   */
  static void arm(String tag, int ctorL, String... steps) throws Exception {
    FastPathBalancedQueueRpcExecutor e = exec(ctorL);
    System.out.println("O51-ARMSTART arm=" + tag + " ctorL=" + ctorL + " name=" + e.getName() + " "
      + state(e));
    long h0 = histo(tag + "-before");
    int totalAccepted = 0;
    for (String st : steps) {
      char k = st.charAt(0);
      int v = Integer.parseInt(st.substring(1));
      if (k == 'r') {
        resize(tag, e, v);
        System.out.println("O51-STEP arm=" + tag + " step=" + st + " " + state(e));
      } else {
        int ok = 0;
        if (k == 'f') {
          ok = flood(e, v);
        } else {
          BlockingQueue<CallRunner> q = e.getQueues().get(0);
          for (int i = 0; i < v; i++) {
            if (q.offer(newCall())) {
              ok++;
            }
          }
        }
        totalAccepted += ok;
        System.out.println("O51-STEP arm=" + tag + " step=" + st + " n=" + v + " accepted=" + ok
          + " " + state(e));
      }
    }
    int ql = e.getQueueLength();
    long qb = queuedBytes(e);
    long h1 = histo(tag + "-after");
    System.out.println("O51-ARM arm=" + tag + " ctorL=" + ctorL + " S=" + S + " totalAccepted="
      + totalAccepted + " " + state(e) + " heapBefore=" + h0 + " heapAfter=" + h1 + " heapDelta="
      + ((h0 < 0 || h1 < 0) ? "NA" : Long.toString(h1 - h0)) + " queueLenAfterHisto="
      + e.getQueueLength() + " queuedBytesAtEnd=" + qb + " queueLenAtEnd=" + ql);
    e.getQueues().get(0).clear();
  }

  /** U6: 16 dispatcher threads released together by a CountDownLatch, 200 dispatches each; fresh executor each. */
  static void race(String tag, int ctorL) throws Exception {
    final int threads = 16, per = 200;
    int maxQ = -1, minQ = Integer.MAX_VALUE;
    StringBuilder acc = new StringBuilder();
    int soft = -1, cap = -1;
    for (int rep = 1; rep <= RACE_REPEATS; rep++) {
      final FastPathBalancedQueueRpcExecutor e = exec(ctorL);
      soft = e.currentQueueLimit;
      cap = capacity(e);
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
            if (e.dispatch(new ProbeCall(new byte[0]))) {
              a.incrementAndGet();
            }
          }
        }, "o51-d" + t);
        ts.add(th);
        th.start();
      }
      go.countDown();
      for (Thread th : ts) {
        th.join();
      }
      int ql = e.getQueueLength();
      maxQ = Math.max(maxQ, ql);
      minQ = Math.min(minQ, ql);
      acc.append(rep == 1 ? "" : ",").append(ql);
      System.out.println("O51-RACE arm=" + tag + " rep=" + rep + " T=" + threads + " D=" + (threads * per)
        + " accepted=" + a.get() + " queueLen=" + ql + " soft=" + soft + " capacity=" + cap);
    }
    System.out.println("O51-RACESUM arm=" + tag + " ctorL=" + ctorL + " soft=" + soft + " capacity="
      + cap + " repeats=" + RACE_REPEATS + " minQueueLen=" + minQ + " maxQueueLen=" + maxQ
      + " queueLens=[" + acc + "]");
  }

  @Test
  public void testAll() throws Exception {
    int h = hardConstant();
    System.out.println("O51-JVM pid=" + pid() + " H=" + h + " mode=" + (INSTCHECK ? "instcheck" : "full")
      + " S=" + S + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((x, y) -> x + "," + y).orElse("?"));
    long t0 = System.currentTimeMillis();
    arm("W", -1, "f1000"); // discarded warm-up arm
    if (h == 250) {
      arm("U1", -1, "f1000");
      arm("U2-200", -1, "f1000", "r200", "f1000");
      arm("U2-250", -1, "f1000", "r250", "f1000", "r1000", "f1000");
      arm("U2-251", -1, "f1000", "r251", "f1000");
      arm("U2-1000", -1, "f1000", "r1000", "f1000");
      arm("U3", 50, "f1000", "r250", "f1000", "r251", "f1000");
      arm("U4", 1000, "f4000");
      arm("U5", -1, "o1000");
      race("U6-250", 250);
      race("U6-100", -1);
    } else if (h == 500) {
      arm("U7a", -1, "f1000", "r500", "f1000");
      arm("U7b", -1, "f1000", "r501", "f1000");
      arm("U7c", 50, "f1000", "r500", "f1000", "r501", "f1000");
      arm("U7d", -1, "o1000");
    } else {
      System.out.println("O51-UNEXPECTED H=" + h);
    }
    System.out.println("O51-END H=" + h + " elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
