/*
 * Stage-4 probe, order 41: hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.
 * Unit tier B2 as amended (A1-A4). Not upstream code. One ordered @Test so the arms run in a fixed order:
 *   W   discarded warm-up arm (same workload as U2, L=10), then every baseline is taken after it;
 *   U1  AdaptiveLifoCoDelCallQueue(C, ..., softLimit=5) offered C+50 calls directly, C in {1,10,250,1000} (1 KiB payloads, A2);
 *   U2  FastPathBalancedQueueRpcExecutor("default.FPBQ", 1 handler, "codel", L), factor 0 -> 1 queue,
 *       one dispatcher, 600 calls of 1 MiB payload each, L in {10,50,100,200,400}; live-heap histogram before/after;
 *   F   FIFO control: the same as U2 with callqueue.type=fifo;
 *   UB  unblocked-handler control: codel, L=10, the handler is never blocked;
 *   U3  16 concurrent dispatcher threads x 100 calls after a barrier, L in {100,250,400};
 *   U4  online resize: from L=100 to 200 then 400 (300 calls after each); from L=300 to 400 (300 calls).
 * The payload (byte[]) is held by the RpcCall stub of each call (a java.lang.reflect.Proxy, not a Mockito mock, so no
 * invocation recording keeps anything reachable), as a real ServerCall holds its request frame. Rejected calls are
 * dropped by the test at once. Heap is read with jcmd GC.class_histogram (live, after a full GC) of this JVM.
 * Every reading is printed as one "O41-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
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
public class TestCodelQueueCapacityBound {

  static final int MIB = 1 << 20;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";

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
            return "O41StubCall(" + held.length + ")";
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

  /** CallRunner whose run() optionally blocks the handler; drop() only counts. */
  static final class ProbeCall extends CallRunner {
    final CountDownLatch started;
    final CountDownLatch release;
    final AtomicInteger ran;
    final AtomicInteger dropped;

    ProbeCall(byte[] payload, CountDownLatch started, CountDownLatch release, AtomicInteger ran,
      AtomicInteger dropped) {
      super(null, stubCall(payload)); // rpcServer null: no addCallSize, as allowed by the ctor
      this.started = started;
      this.release = release;
      this.ran = ran;
      this.dropped = dropped;
    }

    @Override
    public void run() {
      if (started != null) {
        started.countDown();
        try {
          release.await();
        } catch (InterruptedException e) {
          Thread.currentThread().interrupt();
        }
      }
      ran.incrementAndGet();
    }

    @Override
    public void drop() {
      dropped.incrementAndGet();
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
    System.out.println("O41-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

  static Configuration conf(String type, int maxLen) {
    Configuration conf = HBaseConfiguration.create();
    conf.set(RpcExecutor.CALL_QUEUE_TYPE_CONF_KEY, type);
    conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, maxLen);
    conf.setFloat(RpcExecutor.CALL_QUEUE_HANDLER_FACTOR_CONF_KEY, 0f);
    return conf;
  }

  /** A single-handler executor whose handler is held by a first, blocking call. */
  static final class Held {
    final FastPathBalancedQueueRpcExecutor ex;
    final CountDownLatch release = new CountDownLatch(1);
    final AtomicInteger ran = new AtomicInteger();
    final AtomicInteger dropped = new AtomicInteger();
    final int maxLen;

    Held(String type, int maxLen, boolean block) throws Exception {
      this.maxLen = maxLen;
      ex = new FastPathBalancedQueueRpcExecutor("default.FPBQ", 1, type, maxLen, null,
        conf(type, maxLen), null);
      ex.start(0);
      Thread.sleep(300);
      if (!block) {
        release.countDown();
      }
    }

    /** Occupy the single handler with a first call that blocks until close(). */
    void block() throws Exception {
      {
        CountDownLatch started = new CountDownLatch(1);
        boolean ok = ex.dispatch(new ProbeCall(new byte[MIB], started, release, ran, dropped));
        boolean in = started.await(10, TimeUnit.SECONDS);
        System.out.println("O41-HOLD type=" + ex.getName() + " L=" + maxLen + " firstDispatch=" + ok
          + " handlerEntered=" + in);
      }
    }

    BlockingQueue<CallRunner> q() {
      return ex.getQueues().get(0);
    }

    /** Dispatch n calls of size bytes from this thread; returns {accepted, rejected}. */
    int[] dispatch(int n, int size) {
      int a = 0, r = 0;
      for (int i = 0; i < n; i++) {
        if (ex.dispatch(new ProbeCall(new byte[size], null, null, ran, dropped))) {
          a++;
        } else {
          r++;
        }
      }
      return new int[] { a, r };
    }

    void close() throws InterruptedException {
      release.countDown();
      long t0 = System.currentTimeMillis();
      while (ex.getQueueLength() > 0 && System.currentTimeMillis() - t0 < 10000) {
        Thread.sleep(20);
      }
      ex.stop();
    }
  }

  static int capOf(int maxLen) {
    return Math.max(maxLen, 250);
  }

  /** U2 / F / W arm: one dispatcher, 600 calls of 1 MiB, histogram before and at the plateau. */
  static void armU2(String tag, String type, int maxLen) throws Exception {
    Held h = new Held(type, maxLen, true);
    long[] h0 = histo(tag + "-L" + maxLen + "-before");
    h.block();
    int[] ar = h.dispatch(599, MIB);
    int accepted = ar[0] + 1; // + the call held by the handler (dispatched in Held)
    int queueLen = h.ex.getQueueLength();
    int q0 = h.q().size();
    long[] h1 = histo(tag + "-L" + maxLen + "-plateau");
    int queueLenAfter = h.ex.getQueueLength();
    System.out.println("O41-" + tag + " type=" + type + " L=" + maxLen + " cap=" + capOf(maxLen)
      + " currentQueueLimit=" + h.ex.currentQueueLimit + " hardLimit=" + h.ex.queueHardLimit
      + " queueClass=" + h.q().getClass().getSimpleName() + " dispatched=600 accepted=" + accepted
      + " rejected=" + ar[1] + " queueLen=" + queueLen + " q0size=" + q0 + " queueLenAfterHisto="
      + queueLenAfter + " payloadHeldB=" + ((long) accepted * MIB) + " heapDeltaB=" + (h1[0] - h0[0])
      + " bytesBDeltaB=" + (h1[1] - h0[1]) + " ranDuringHold=" + h.ran.get() + " droppedDuringHold="
      + h.dropped.get());
    h.close();
    System.out.println("O41-" + tag + "-AFTER type=" + type + " L=" + maxLen + " ran=" + h.ran.get()
      + " dropped=" + h.dropped.get() + " queueLenAfterRelease=" + h.ex.getQueueLength());
  }

  static void armU1(int cap) {
    LongAdder d = new LongAdder(), s = new LongAdder();
    AdaptiveLifoCoDelCallQueue q = new AdaptiveLifoCoDelCallQueue(cap, 100, 100, 0.8, d, s, 5);
    AtomicInteger ran = new AtomicInteger(), dr = new AtomicInteger();
    int accepted = 0, rejected = 0, firstFalseAt = -1;
    for (int i = 1; i <= cap + 50; i++) {
      if (q.offer(new ProbeCall(new byte[1024], null, null, ran, dr))) {
        accepted++;
        if (firstFalseAt > 0) {
          System.out.println("O41-U1-ANOMALY cap=" + cap + " accepted after a refusal at offer " + i);
        }
      } else {
        rejected++;
        if (firstFalseAt < 0) {
          firstFalseAt = i;
        }
      }
    }
    System.out.println("O41-U1 cap=" + cap + " softLimit=5 offered=" + (cap + 50) + " accepted="
      + accepted + " rejected=" + rejected + " firstFalseAt=" + firstFalseAt + " size=" + q.size());
  }

  static void armU3(int maxLen) throws Exception {
    final Held h = new Held("codel", maxLen, true);
    h.block();
    final int threads = 16, per = 100;
    final CyclicBarrier barrier = new CyclicBarrier(threads);
    final AtomicInteger maxSeen = new AtomicInteger(), acc = new AtomicInteger(),
        rej = new AtomicInteger();
    final AtomicLong overCap = new AtomicLong();
    final int cap = capOf(maxLen);
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      Thread th = new Thread(() -> {
        try {
          barrier.await();
        } catch (Exception e) {
          throw new RuntimeException(e);
        }
        for (int i = 0; i < per; i++) {
          if (h.ex.dispatch(new ProbeCall(new byte[MIB], null, null, h.ran, h.dropped))) {
            acc.incrementAndGet();
            int sz = h.q().size();
            maxSeen.accumulateAndGet(sz, Math::max);
            if (sz > cap) {
              overCap.incrementAndGet();
            }
          } else {
            rej.incrementAndGet();
          }
        }
      }, "o41-d" + t);
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    System.out.println("O41-U3 L=" + maxLen + " cap=" + cap + " D=" + threads + " dispatched="
      + (threads * per) + " acceptedQueued=" + acc.get() + " rejected=" + rej.get() + " finalSize="
      + h.q().size() + " maxSeen=" + maxSeen.get() + " samplesOverCap=" + overCap.get()
      + " ranDuringHold=" + h.ran.get());
    h.close();
  }

  static void armU4(int start, int[] steps) throws Exception {
    Held h = new Held("codel", start, true);
    h.block();
    int[] ar = h.dispatch(599, MIB);
    System.out.println("O41-U4 start=" + start + " step=initial limit=" + h.ex.currentQueueLimit
      + " hardLimit=" + h.ex.queueHardLimit + " accepted=" + ar[0] + " rejected=" + ar[1]
      + " queueLen=" + h.ex.getQueueLength());
    for (int to : steps) {
      Configuration c = conf("codel", to);
      h.ex.resizeQueues(c);
      h.ex.onConfigurationChange(c);
      int[] r2 = h.dispatch(300, MIB);
      System.out.println("O41-U4 start=" + start + " step=resize" + to + " limit="
        + h.ex.currentQueueLimit + " hardLimit=" + h.ex.queueHardLimit + " accepted=" + r2[0]
        + " rejected=" + r2[1] + " queueLen=" + h.ex.getQueueLength());
    }
    h.close();
  }

  static void armUB() throws Exception {
    Held h = new Held("codel", 10, false);
    long[] h0 = histo("UB-L10-before");
    int[] ar = h.dispatch(600, MIB);
    long t0 = System.currentTimeMillis();
    while ((h.ran.get() + h.dropped.get() < ar[0]) && System.currentTimeMillis() - t0 < 10000) {
      Thread.sleep(20);
    }
    int ql = h.ex.getQueueLength();
    long[] h1 = histo("UB-L10-after");
    System.out.println("O41-UB type=codel L=10 handlerBlocked=false dispatched=600 accepted=" + ar[0]
      + " rejected=" + ar[1] + " ran=" + h.ran.get() + " dropped=" + h.dropped.get()
      + " queueLenAfterSettle=" + ql + " heapDeltaB=" + (h1[0] - h0[0]) + " bytesBDeltaB="
      + (h1[1] - h0[1]));
    h.close();
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O41-JVM pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, b) -> a + "," + b).orElse("?"));
    long t0 = System.currentTimeMillis();
    armU2("W", "codel", 10); // discarded warm-up arm
    for (int c : new int[] { 1, 10, 250, 1000 }) {
      armU1(c);
    }
    for (int l : new int[] { 10, 50, 100, 200, 400 }) {
      armU2("U2", "codel", l);
    }
    for (int l : new int[] { 10, 50, 100, 200, 400 }) {
      armU2("F", "fifo", l);
    }
    armUB();
    for (int l : new int[] { 100, 250, 400 }) {
      armU3(l);
    }
    armU4(100, new int[] { 200, 400 });
    armU4(300, new int[] { 400 });
    System.out.println("O41-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
