/*
 * Stage-4 probe, order 52: hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.
 * Unit tier B2 as amended (A1-A3, 2026-12-08). Not upstream code. File name and package as filed (B2a).
 * One ordered @Test so the arms run in a fixed order (JUnit 5 does not fix method order):
 *   W    discarded warm-up arm (the U arm at L=10 with 1 MiB payloads); every baseline is taken after it;
 *   U    for L in {0, 5, unset(-> 10), 50, 100, 200, 300}: new SimpleRpcScheduler(conf, 1, 0, 0, prio, QOS_THRESHOLD),
 *        started; the single handler is held (latch) by the first accepted task; one dispatcher offers D = 400 tasks
 *        of S = 1 MiB; counts, CallQueueInfo bytes and the live-heap histogram before/after (as filed B2c-B2e);
 *   C    concurrent variant at L=50: the handler held, then 8 threads x 100 tasks after a CyclicBarrier, 20 repeats;
 *   O    online sub-case: L=100 filled, onConfigurationChange to 20, drain, refill, then 400 (refused, > hard 250);
 *   DC   control "no blocked handler" at L=100: latch released first, 400 x 1 MiB paced (each waits until the
 *        previous ran); DCU the same unpaced (recorded only);
 *   PH   control "payload halved": U arm at L=100 with S = 512 KiB.
 * The payload byte[] is a field of the CallRunner subclass (as filed); its RpcCall is a java.lang.reflect.Proxy stub
 * (no Mockito: Mockito keeps every invocation's arguments reachable). Heap is read with jcmd GC.class_histogram of this
 * JVM (live objects after a full GC, after runFinalization + System.gc() twice). Every reading is printed as one
 * "O52-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.EnvironmentEdgeManager;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hbase.thirdparty.com.google.protobuf.Message;

import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.RequestHeader;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestCallQueueLengthCap {

  /** O52_MODE=instcheck (environment): the pre-freeze instrument check, a reduced run (D = 60, S = 64 KiB, other L). */
  static final boolean IC = "instcheck".equals(System.getenv("O52_MODE"));
  static final int MIB = IC ? 1 << 16 : 1 << 20;
  static final int D = IC ? 60 : 400;
  static final String KEY = "hbase.ipc.server.max.callqueue.length";
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final RequestHeader HEADER = RequestHeader.newBuilder().setMethodName("mutate").build();

  static final PriorityFunction PRIO = new PriorityFunction() {
    @Override
    public int getPriority(RequestHeader header, Message param, User user) {
      return HConstants.NORMAL_QOS;
    }

    @Override
    public long getDeadline(RequestHeader header, Message param) {
      return 0;
    }
  };

  /** RpcCall stub (no payload; the payload is a field of the CallRunner, as filed). */
  static RpcCall stubCall(final long size) {
    final long recv = EnvironmentEdgeManager.currentTime();
    InvocationHandler h = (proxy, m, args) -> {
      switch (m.getName()) {
        case "getHeader":
          return HEADER;
        case "getReceiveTime":
          return recv;
        case "getSize":
          return size;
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
          return "O52StubCall(" + size + ")";
        default:
          Class<?> rt = m.getReturnType();
          if (rt == Optional.class) {
            return Optional.empty();
          }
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
    };
    return (RpcCall) Proxy.newProxyInstance(RpcCall.class.getClassLoader(),
      new Class<?>[] { RpcCall.class }, h);
  }

  /** The filed task: a CallRunner holding byte[SIZE] whose run() waits on the release latch. */
  static final class Task extends CallRunner {
    final byte[] payload;
    final CountDownLatch release;
    final AtomicInteger started;
    final AtomicInteger ran;

    Task(int size, CountDownLatch release, AtomicInteger started, AtomicInteger ran) {
      super(null, stubCall(size));
      this.payload = new byte[size];
      this.release = release;
      this.started = started;
      this.ran = ran;
    }

    @Override
    public void run() {
      started.incrementAndGet();
      try {
        release.await();
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
      ran.incrementAndGet();
    }

    @Override
    public void drop() {
    }
  }

  static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  /** Live-heap histogram of this JVM: returns {Total bytes, [B bytes}. */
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
    System.out.println("O52-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

  static Configuration conf(Integer L) {
    Configuration conf = HBaseConfiguration.create();
    if (L != null) {
      conf.setInt(KEY, L);
    } else {
      conf.unset(KEY);
    }
    return conf;
  }

  static RpcExecutor callExecutor(SimpleRpcScheduler s) throws Exception {
    Field f = SimpleRpcScheduler.class.getDeclaredField("callExecutor");
    f.setAccessible(true);
    return (RpcExecutor) f.get(s);
  }

  @SuppressWarnings("unchecked")
  static int idleHandlers(RpcExecutor ex) throws Exception {
    Field f = FastPathBalancedQueueRpcExecutor.class.getDeclaredField("fastPathHandlerStack");
    f.setAccessible(true);
    return ((Deque<Object>) f.get(ex)).size();
  }

  static void waitIdle(RpcExecutor ex, int n) throws Exception {
    long t0 = System.currentTimeMillis();
    while (idleHandlers(ex) < n && System.currentTimeMillis() - t0 < 10000) {
      Thread.sleep(10);
    }
  }

  static void waitCount(AtomicInteger c, int n) throws Exception {
    long t0 = System.currentTimeMillis();
    while (c.get() < n && System.currentTimeMillis() - t0 < 10000) {
      Thread.sleep(5);
    }
  }

  static long queuedBytes(SimpleRpcScheduler s) {
    CallQueueInfo info = s.getCallQueueInfo();
    long b = 0;
    for (String m : info.getCalledMethodNames("Call Queue")) {
      b += info.getCallMethodSize("Call Queue", m);
    }
    return b;
  }

  static int handlerCount(RpcExecutor ex) throws Exception {
    Field f = RpcExecutor.class.getDeclaredField("handlerCount");
    f.setAccessible(true);
    return f.getInt(ex);
  }

  static String desc(RpcExecutor ex) throws Exception {
    BlockingQueue<CallRunner> q = ex.getQueues().get(0);
    return "name=" + ex.getName() + " numQueues=" + ex.getQueues().size() + " handlerCount="
      + handlerCount(ex) + " currentQueueLimit=" + ex.currentQueueLimit + " queueHardLimit="
      + ex.queueHardLimit + " queueClass=" + q.getClass().getSimpleName() + " capacity="
      + (q.size() + q.remainingCapacity());
  }

  static SimpleRpcScheduler sched(Integer L) {
    return new SimpleRpcScheduler(conf(L), 1, 0, 0, PRIO, HConstants.QOS_THRESHOLD);
  }

  /** U / W / PH arm (B2c single-threaded dispatch). */
  static void armU(String tag, Integer L, int size) throws Exception {
    SimpleRpcScheduler s = sched(L);
    RpcExecutor ex = callExecutor(s);
    s.start();
    waitIdle(ex, 1);
    String d = desc(ex);
    CountDownLatch release = new CountDownLatch(1);
    AtomicInteger started = new AtomicInteger(), ran = new AtomicInteger();
    long[] h0 = histo(tag + "-L" + L + "-before");
    int a = 0, r = 0, firstFalseAt = -1, acceptAfterRefusal = 0;
    for (int i = 1; i <= D; i++) {
      boolean ok = s.dispatch(new Task(size, release, started, ran));
      if (ok) {
        a++;
        if (firstFalseAt > 0) {
          acceptAfterRefusal++;
        }
      } else {
        r++;
        if (firstFalseAt < 0) {
          firstFalseAt = i;
        }
      }
      if (i == 1 && ok) {
        waitCount(started, 1); // the handler holds task 1 before the rest are offered
      }
    }
    int ql = s.getGeneralQueueLength();
    long qb = queuedBytes(s);
    long[] h1 = histo(tag + "-L" + L + "-after");
    System.out.println("O52-" + tag + " L=" + (L == null ? "unset" : L) + " T=1 S=" + size + " " + d + " D=" + D
      + " accepted=" + a + " rejected=" + r + " queueLen=" + ql + " firstFalseAt=" + firstFalseAt
      + " acceptAfterRefusal=" + acceptAfterRefusal + " started=" + started.get() + " queuedBytes=" + qb
      + " heapDeltaB=" + (h1[0] - h0[0]) + " bytesBDeltaB=" + (h1[1] - h0[1]) + " queueLenAfterHisto="
      + s.getGeneralQueueLength());
    release.countDown();
    waitCount(ran, a);
    s.stop();
  }

  /** C arm (B2c concurrent variant): L=50, the handler held, 8 threads x 100 after a barrier, 20 repeats. */
  static void armC() throws Exception {
    final int threads = 8, per = IC ? 10 : 100, L = IC ? 5 : 50, reps = IC ? 3 : 20;
    int min = Integer.MAX_VALUE, max = -1;
    StringBuilder acc = new StringBuilder();
    for (int rep = 1; rep <= reps; rep++) {
      final SimpleRpcScheduler s = sched(L);
      RpcExecutor ex = callExecutor(s);
      s.start();
      waitIdle(ex, 1);
      final CountDownLatch release = new CountDownLatch(1);
      final AtomicInteger started = new AtomicInteger(), ran = new AtomicInteger();
      boolean first = s.dispatch(new Task(0, release, started, ran));
      waitCount(started, 1);
      final AtomicInteger a = new AtomicInteger(), rj = new AtomicInteger();
      final CyclicBarrier barrier = new CyclicBarrier(threads);
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        Thread th = new Thread(() -> {
          try {
            barrier.await();
          } catch (Exception e) {
            throw new RuntimeException(e);
          }
          for (int i = 0; i < per; i++) {
            if (s.dispatch(new Task(0, release, started, ran))) {
              a.incrementAndGet();
            } else {
              rj.incrementAndGet();
            }
          }
        }, "o52-d" + t);
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) {
        th.join();
      }
      int ql = s.getGeneralQueueLength();
      System.out.println("O52-C L=" + L + " rep=" + rep + " T=" + threads + " D=" + (threads * per) + " first="
        + first + " started=" + started.get() + " accepted=" + a.get() + " rejected=" + rj.get() + " queueLen=" + ql
        + " " + desc(ex));
      min = Math.min(min, ql);
      max = Math.max(max, ql);
      acc.append(rep == 1 ? "" : ",").append(ql);
      release.countDown();
      waitCount(ran, a.get() + 1);
      s.stop();
    }
    System.out.println("O52-CSUM L=" + L + " T=8 D=" + (threads * per) + " repeats=" + reps + " minQueueLen=" + min + " maxQueueLen=" + max
      + " queueLen=[" + acc + "]");
  }

  static int offer(SimpleRpcScheduler s, int n, CountDownLatch rel, AtomicInteger st, AtomicInteger ran,
    boolean holdFirst) throws Exception {
    int a = 0;
    for (int i = 0; i < n; i++) {
      boolean ok = s.dispatch(new Task(0, rel, st, ran));
      if (ok) {
        a++;
        if (holdFirst && a == 1) {
          waitCount(st, st.get() == 0 ? 1 : st.get());
        }
      }
    }
    return a;
  }

  /** O arm (B2b online sub-case). */
  static void armO() throws Exception {
    Configuration conf = conf(100);
    SimpleRpcScheduler s = new SimpleRpcScheduler(conf, 1, 0, 0, PRIO, HConstants.QOS_THRESHOLD);
    RpcExecutor ex = callExecutor(s);
    s.start();
    waitIdle(ex, 1);
    CountDownLatch rel1 = new CountDownLatch(1);
    AtomicInteger st = new AtomicInteger(), ran = new AtomicInteger();
    int a1 = s.dispatch(new Task(0, rel1, st, ran)) ? 1 : 0;
    waitCount(st, 1);
    a1 += offer(s, 149, rel1, st, ran, false);
    int q1 = s.getGeneralQueueLength();
    System.out.println("O52-O1 step=fill100 accepted=" + a1 + " queueLen=" + q1 + " " + desc(ex));
    conf.setInt(KEY, 20);
    s.onConfigurationChange(conf);
    int a2 = offer(s, 50, rel1, st, ran, false);
    int q2 = s.getGeneralQueueLength();
    System.out.println("O52-O2 step=lowerTo20 accepted=" + a2 + " queueLen=" + q2 + " " + desc(ex));
    rel1.countDown();
    waitCount(ran, a1);
    waitIdle(ex, 1);
    int q3 = s.getGeneralQueueLength();
    CountDownLatch rel2 = new CountDownLatch(1);
    int st0 = st.get();
    int a3 = s.dispatch(new Task(0, rel2, st, ran)) ? 1 : 0;
    waitCount(st, st0 + 1);
    a3 += offer(s, 149, rel2, st, ran, false);
    int q4 = s.getGeneralQueueLength();
    System.out.println("O52-O3 step=drainRefill20 queueLenAfterDrain=" + q3 + " accepted=" + a3 + " queueLen=" + q4
      + " " + desc(ex));
    conf.setInt(KEY, 400);
    s.onConfigurationChange(conf);
    int a4 = offer(s, 50, rel2, st, ran, false);
    int q5 = s.getGeneralQueueLength();
    System.out.println("O52-O4 step=raiseTo400 accepted=" + a4 + " queueLen=" + q5 + " " + desc(ex));
    rel2.countDown();
    waitCount(ran, a1 + a3 + a4);
    s.stop();
  }

  /** DC / DCU arm (B2h control 1): no blocked handler at L=100, 400 x 1 MiB, paced or unpaced. */
  static void armDC(String tag, boolean paced) throws Exception {
    SimpleRpcScheduler s = sched(IC ? 20 : 100);
    RpcExecutor ex = callExecutor(s);
    s.start();
    waitIdle(ex, 1);
    CountDownLatch release = new CountDownLatch(1);
    release.countDown(); // released first: the handler never blocks
    AtomicInteger st = new AtomicInteger(), ran = new AtomicInteger();
    long[] h0 = histo(tag + "-before");
    int a = 0, r = 0, maxQ = 0, timeouts = 0;
    for (int i = 0; i < D; i++) {
      if (s.dispatch(new Task(MIB, release, st, ran))) {
        a++;
      } else {
        r++;
      }
      maxQ = Math.max(maxQ, s.getGeneralQueueLength());
      if (paced) {
        long t0 = System.currentTimeMillis();
        while (ran.get() < a && System.currentTimeMillis() - t0 < 1000) {
          Thread.yield();
        }
        if (ran.get() < a) {
          timeouts++;
        }
      }
    }
    waitCount(ran, a);
    int ql = s.getGeneralQueueLength();
    long[] h1 = histo(tag + "-after");
    System.out.println("O52-" + tag + " L=" + (IC ? 20 : 100) + " paced=" + paced + " S=" + MIB + " " + desc(ex) + " D=" + D + " accepted="
      + a + " rejected=" + r + " ran=" + ran.get() + " maxQueueLenSeen=" + maxQ + " queueLen=" + ql
      + " paceTimeouts=" + timeouts + " heapDeltaB=" + (h1[0] - h0[0]) + " bytesBDeltaB=" + (h1[1] - h0[1]));
    s.stop();
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O52-JVM mode=" + (IC ? "instcheck" : "run") + " pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((x, y) -> x + "," + y).orElse("?"));
    long t0 = System.currentTimeMillis();
    armU("W", 10, MIB); // discarded warm-up arm
    Integer[] ls = IC ? new Integer[] { 0, 3, null, 20 } : new Integer[] { 0, 5, null, 50, 100, 200, 300 };
    for (Integer l : ls) {
      armU("U", l, MIB);
    }
    armC();
    armO();
    armDC("DC", true);
    armDC("DCU", false);
    armU("PH", IC ? 20 : 100, MIB / 2);
    System.out.println("O52-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
