/*
 * Stage-4 probe, order 43: hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.
 * Unit tier B2 as amended (A1-A4, 2026-12-08). Not upstream code. One ordered @Test so the arms run in a fixed order:
 *   W    discarded warm-up arm (the memory arm at L=10), every baseline is taken after it;
 *   N    normalSingleThread(L): BalancedQueueRpcExecutor("default.BQ", 1, "fifo", L) not started, one dispatcher, D calls;
 *   H    hardOnlySingleThread(L): the same, with currentQueueLimit = Integer.MAX_VALUE (line 59 disabled, line 62 alone);
 *   R    normalRace16(L): 16 dispatcher threads after a CyclicBarrier, D/16 calls each, 20 repeats (fresh executor each);
 *   M    memory(L): normal, one dispatcher, 1 MiB payload per call, live-heap histogram before/after;
 *   MH   memory hard-only at L=10 (line 62 alone holds the payloads; added arm, A2);
 *   P0   payload control: memory arm at L=400 with a 0-byte payload;
 *   DR   drain control: the executor started (one consuming handler), L=10, 400 calls paced (each waits until the
 *        previous one ran); DRU the same unpaced (recorded only).
 * D = 400 for L <= 250, 550 for L = 400 (race at L = 400: 16 x 35 = 560).
 * The payload (byte[]) is held by the RpcCall stub of each call (a java.lang.reflect.Proxy, not a Mockito mock), as a
 * real ServerCall holds its request frame. Rejected calls are dropped at once. Heap is read with jcmd
 * GC.class_histogram (live objects after a full GC) of this JVM. Every reading is printed as one "O43-..." line; the
 * frozen bands are applied by analyze.py, not by assertions.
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
import java.util.concurrent.CyclicBarrier;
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
public class TestCallQueueHardLimit {

  static final int MIB = 1 << 20;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final int[] LS = { 10, 100, 250, 400 };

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
            return "O43StubCall(" + held.length + ")";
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

  /** CallRunner whose run() only counts (no RpcServer: the ctor adds no call size). */
  static final class ProbeCall extends CallRunner {
    final AtomicInteger ran;

    ProbeCall(byte[] payload, AtomicInteger ran) {
      super(null, stubCall(payload));
      this.ran = ran;
    }

    @Override
    public void run() {
      ran.incrementAndGet();
    }

    @Override
    public void drop() {
    }
  }

  /** Test subclass for the hard-only variant: line 59 disabled, so line 62 (offer) is the only check. */
  static final class HardOnlyExecutor extends BalancedQueueRpcExecutor {
    HardOnlyExecutor(String name, int handlers, String type, int maxLen, Configuration conf) {
      super(name, handlers, type, maxLen, null, conf, null);
      currentQueueLimit = Integer.MAX_VALUE;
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
    System.out.println("O43-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

  static Configuration conf() {
    Configuration conf = HBaseConfiguration.create();
    conf.setFloat(RpcExecutor.CALL_QUEUE_HANDLER_FACTOR_CONF_KEY, 0f);
    return conf;
  }

  static BalancedQueueRpcExecutor exec(boolean hardOnly, int maxLen) {
    return hardOnly ? new HardOnlyExecutor("default.BQ", 1, "fifo", maxLen, conf())
      : new BalancedQueueRpcExecutor("default.BQ", 1, "fifo", maxLen, null, conf(), null);
  }

  static int dOf(int maxLen) {
    return maxLen == 400 ? 550 : 400;
  }

  static long summaryBytes(RpcExecutor ex) {
    long s = 0;
    for (Map.Entry<String, Long> e : ex.getCallQueueSizeSummary().entrySet()) {
      s += e.getValue();
    }
    return s;
  }

  static String desc(BalancedQueueRpcExecutor ex) {
    BlockingQueue<CallRunner> q = ex.getQueues().get(0);
    return "name=" + ex.getName() + " numQueues=" + ex.getQueues().size() + " currentQueueLimit="
      + ex.currentQueueLimit + " queueHardLimit=" + ex.queueHardLimit + " queueClass="
      + q.getClass().getSimpleName() + " capacity=" + (q.size() + q.remainingCapacity());
  }

  /** N / H arm: one dispatcher, D calls with an empty payload. */
  static void armCount(String tag, boolean hardOnly, int maxLen) {
    BalancedQueueRpcExecutor ex = exec(hardOnly, maxLen);
    String d = desc(ex);
    AtomicInteger ran = new AtomicInteger();
    int D = dOf(maxLen), a = 0, r = 0, firstFalseAt = -1, acceptAfterRefusal = 0;
    for (int i = 1; i <= D; i++) {
      if (ex.dispatch(new ProbeCall(new byte[0], ran))) {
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
    }
    System.out.println("O43-" + tag + " L=" + maxLen + " variant=" + (hardOnly ? "hard-only" : "normal")
      + " T=1 " + d + " D=" + D + " accepted=" + a + " rejected=" + r + " queueLen="
      + ex.getQueueLength() + " firstFalseAt=" + firstFalseAt + " acceptAfterRefusal="
      + acceptAfterRefusal + " summaryBytes=" + summaryBytes(ex) + " ran=" + ran.get());
  }

  /** R arm: 16 threads, 20 repeats, fresh executor each repeat. */
  static void armRace(int maxLen) throws Exception {
    final int threads = 16;
    final int per = maxLen == 400 ? 35 : 25;
    int D = threads * per, min = Integer.MAX_VALUE, max = -1;
    StringBuilder acc = new StringBuilder();
    for (int rep = 1; rep <= 20; rep++) {
      final BalancedQueueRpcExecutor ex = exec(false, maxLen);
      final AtomicInteger a = new AtomicInteger(), rj = new AtomicInteger(), ran = new AtomicInteger();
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
            if (ex.dispatch(new ProbeCall(new byte[0], ran))) {
              a.incrementAndGet();
            } else {
              rj.incrementAndGet();
            }
          }
        }, "o43-d" + t);
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) {
        th.join();
      }
      int ql = ex.getQueueLength();
      System.out.println("O43-R L=" + maxLen + " rep=" + rep + " T=" + threads + " D=" + D + " accepted="
        + a.get() + " rejected=" + rj.get() + " queueLen=" + ql + " queueHardLimit=" + ex.queueHardLimit);
      min = Math.min(min, a.get());
      max = Math.max(max, a.get());
      acc.append(rep == 1 ? "" : ",").append(a.get());
    }
    System.out.println("O43-RSUM L=" + maxLen + " T=16 D=" + D + " repeats=20 minAccepted=" + min
      + " maxAccepted=" + max + " accepted=[" + acc + "]");
  }

  /** M / MH / P0 / W arm: one dispatcher, D calls with a payload of size bytes; histogram before and after. */
  static void armMem(String tag, boolean hardOnly, int maxLen, int size) throws Exception {
    BalancedQueueRpcExecutor ex = exec(hardOnly, maxLen);
    String d = desc(ex);
    AtomicInteger ran = new AtomicInteger();
    int D = dOf(maxLen);
    long[] h0 = histo(tag + "-L" + maxLen + "-before");
    int a = 0, r = 0;
    for (int i = 0; i < D; i++) {
      if (ex.dispatch(new ProbeCall(new byte[size], ran))) {
        a++;
      } else {
        r++;
      }
    }
    long sb = summaryBytes(ex);
    int ql = ex.getQueueLength();
    long[] h1 = histo(tag + "-L" + maxLen + "-after");
    System.out.println("O43-" + tag + " L=" + maxLen + " variant=" + (hardOnly ? "hard-only" : "normal")
      + " T=1 S=" + size + " " + d + " D=" + D + " accepted=" + a + " rejected=" + r + " queueLen=" + ql
      + " summaryBytes=" + sb + " heapDeltaB=" + (h1[0] - h0[0]) + " bytesBDeltaB=" + (h1[1] - h0[1])
      + " queueLenAfterHisto=" + ex.getQueueLength());
    ex.getQueues().get(0).clear();
  }

  /** DR / DRU arm: executor started with one consuming handler; paced or unpaced dispatch of 400 calls at L=10. */
  static void armDrain(String tag, boolean paced) throws Exception {
    BalancedQueueRpcExecutor ex = exec(false, 10);
    ex.start(0);
    Thread.sleep(300);
    AtomicInteger ran = new AtomicInteger();
    int a = 0, r = 0, maxQ = 0, timeouts = 0;
    for (int i = 0; i < 400; i++) {
      if (ex.dispatch(new ProbeCall(new byte[0], ran))) {
        a++;
      } else {
        r++;
      }
      maxQ = Math.max(maxQ, ex.getQueueLength());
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
    long t0 = System.currentTimeMillis();
    while (ran.get() < a && System.currentTimeMillis() - t0 < 10000) {
      Thread.sleep(10);
    }
    System.out.println("O43-" + tag + " L=10 paced=" + paced + " " + desc(ex) + " D=400 accepted=" + a
      + " rejected=" + r + " ran=" + ran.get() + " maxQueueLenSeen=" + maxQ + " queueLenAfterSettle="
      + ex.getQueueLength() + " paceTimeouts=" + timeouts);
    ex.stop();
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O43-JVM pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((x, y) -> x + "," + y).orElse("?"));
    long t0 = System.currentTimeMillis();
    armMem("W", false, 10, MIB); // discarded warm-up arm
    for (int l : LS) {
      armCount("N", false, l);
    }
    for (int l : LS) {
      armCount("H", true, l);
    }
    for (int l : LS) {
      armRace(l);
    }
    for (int l : LS) {
      armMem("M", false, l, MIB);
    }
    armMem("MH", true, 10, MIB);
    armMem("P0", false, 400, 0);
    armDrain("DR", true);
    armDrain("DRU", false);
    System.out.println("O43-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
