/*
 * Stage-4 probe, order 42: hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.
 * Unit tier B2 as amended (A1-A3). Not upstream code. One ordered @Test so the arms run in a fixed order:
 *   W   discarded warm-up arm (the scheduler arm at L=50), every baseline below is taken after it;
 *   D   direct queue: new AdaptiveLifoCoDelCallQueue(C, 3600000, 100, 0.8, ., ., C), K=800 offers of 1 MiB, C in {250,300,600};
 *   S   SimpleRpcScheduler(conf, 1 handler, 0, 0, prio, QOS_THRESHOLD), callqueue.type=codel, target delay 3600000,
 *       handler blocked by the first call, then 799 dispatches of 1 MiB, L in {50,250,300,600};
 *   SF  the same with callqueue.type=fifo (B2e step 3 control);
 *   R   race: same set-up as S, after the handler is busy 8 threads released by a CyclicBarrier each dispatch 100 calls;
 *       20 trials per L, L in {50,300,600}.
 * The payload (byte[]) is held by the RpcCall stub of each call (a java.lang.reflect.Proxy, not a Mockito mock, so no
 * invocation recording keeps anything reachable), as a real ServerCall holds its request frame (A2). Rejected calls are
 * dropped by the test at once. Heap is read with jcmd GC.class_histogram (live, after a full GC) of this JVM (A2).
 * Every reading is printed as one "O42-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;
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

  static final int S = 1 << 20, K = 800;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final RequestHeader HEADER =
    RequestHeader.newBuilder().setPriority(HConstants.NORMAL_QOS).setCallId(1).build();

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
          case "getHeader":
            return HEADER;
          case "getRequestUser":
          case "getRequestUserName":
          case "getClientCertificateChain":
          case "getRemoteAddress":
            return Optional.empty();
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
            return "O42StubCall(" + held.length + ")";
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
            if (rt == Optional.class) {
              return Optional.empty();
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

  /** Live-heap histogram of this JVM after runFinalization + GC twice: returns {Total bytes, [B bytes}. */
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
    System.out.println("O42-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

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

  static Configuration conf(String type, int l) {
    Configuration conf = HBaseConfiguration.create();
    conf.set(RpcExecutor.CALL_QUEUE_TYPE_CONF_KEY, type);
    conf.setInt(RpcExecutor.CALL_QUEUE_CODEL_TARGET_DELAY, 3_600_000);
    conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, l);
    conf.setInt(HConstants.REGION_SERVER_HANDLER_COUNT, 1);
    return conf;
  }

  /** A started SimpleRpcScheduler whose single general handler is held by a first, blocking call. */
  static final class Held {
    final SimpleRpcScheduler s;
    final CountDownLatch release = new CountDownLatch(1);
    final AtomicInteger ran = new AtomicInteger();
    final AtomicInteger dropped = new AtomicInteger();
    final int l;
    boolean firstOk, entered;

    Held(String type, int l) throws Exception {
      this.l = l;
      s = new SimpleRpcScheduler(conf(type, l), 1, 0, 0, PRIO, HConstants.QOS_THRESHOLD);
      s.init(new RpcScheduler.Context() {
        @Override
        public InetSocketAddress getListenerAddress() {
          return InetSocketAddress.createUnresolved("127.0.0.1", 1000);
        }
      });
      s.start();
      Thread.sleep(300);
    }

    void block() throws Exception {
      CountDownLatch started = new CountDownLatch(1);
      firstOk = s.dispatch(new ProbeCall(new byte[S], started, release, ran, dropped));
      entered = started.await(10, TimeUnit.SECONDS);
    }

    RpcExecutor ex() {
      try {
        java.lang.reflect.Field f = SimpleRpcScheduler.class.getDeclaredField("callExecutor");
        f.setAccessible(true);
        return (RpcExecutor) f.get(s);
      } catch (ReflectiveOperationException e) {
        throw new RuntimeException(e);
      }
    }

    String desc() {
      RpcExecutor ex = ex();
      return "executor=" + ex.getName() + " queueClass=" + ex.getQueues().get(0).getClass().getSimpleName()
        + " numQueues=" + ex.getQueues().size() + " currentQueueLimit=" + ex.currentQueueLimit
        + " hardLimit=" + ex.queueHardLimit + " firstDispatch=" + firstOk + " handlerEntered=" + entered
        + " activeGeneralHandlers=" + s.getActiveGeneralRpcHandlerCount();
    }

    int[] dispatch(int n) {
      int a = 0, r = 0;
      for (int i = 0; i < n; i++) {
        if (s.dispatch(new ProbeCall(new byte[S], null, null, ran, dropped))) {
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
      while (s.getGeneralQueueLength() > 0 && System.currentTimeMillis() - t0 < 20000) {
        Thread.sleep(20);
      }
      s.stop();
    }
  }

  /** B2e direct-queue test: K offers of 1 MiB straight to the CoDel queue (line 188). */
  static void armD(int c) throws Exception {
    AdaptiveLifoCoDelCallQueue q = new AdaptiveLifoCoDelCallQueue(c, 3_600_000, 100, 0.8,
      new LongAdder(), new LongAdder(), c);
    AtomicInteger ran = new AtomicInteger(), dr = new AtomicInteger();
    long[] h0 = histo("D-C" + c + "-before");
    int ok = 0, no = 0, firstFalseAt = -1, acceptAfterRefusal = 0;
    for (int i = 1; i <= K; i++) {
      if (q.offer(new ProbeCall(new byte[S], null, null, ran, dr))) {
        ok++;
        if (firstFalseAt > 0) {
          acceptAfterRefusal++;
        }
      } else {
        no++;
        if (firstFalseAt < 0) {
          firstFalseAt = i;
        }
      }
    }
    long[] h1 = histo("D-C" + c + "-after");
    System.out.println("O42-D C=" + c + " offered=" + K + " accepted=" + ok + " rejected=" + no
      + " firstFalseAt=" + firstFalseAt + " acceptAfterRefusal=" + acceptAfterRefusal + " size="
      + q.size() + " heapDeltaB=" + (h1[0] - h0[0]) + " bytesBDeltaB=" + (h1[1] - h0[1]));
    // (no q.clear(): AdaptiveLifoCoDelCallQueue supports only take() and offer(); q is garbage after this method — instrument defect D1, 2026-12-08)
  }

  /** B2e scheduler test (codel) and its fifo control: first call held, then K-1 dispatches. */
  static void armS(String tag, String type, int l) throws Exception {
    Held h = new Held(type, l);
    long[] h0 = histo(tag + "-L" + l + "-before");
    h.block();
    int[] ar = h.dispatch(K - 1);
    int queueLen = h.s.getGeneralQueueLength();
    long[] h1 = histo(tag + "-L" + l + "-plateau");
    System.out.println("O42-" + tag + " type=" + type + " L=" + l + " " + h.desc() + " dispatched="
      + (K - 1) + " accepted=" + ar[0] + " rejected=" + ar[1] + " queueLen=" + queueLen
      + " queueLenAfterHisto=" + h.s.getGeneralQueueLength() + " heapDeltaB=" + (h1[0] - h0[0])
      + " bytesBDeltaB=" + (h1[1] - h0[1]) + " callsDropped=" + h.s.getNumGeneralCallsDropped()
      + " ranDuringHold=" + h.ran.get() + " droppedDuringHold=" + h.dropped.get());
    h.close();
    System.out.println("O42-" + tag + "-AFTER L=" + l + " ran=" + h.ran.get() + " dropped="
      + h.dropped.get());
  }

  /** B2e race variant: 8 dispatcher threads after a CyclicBarrier, 100 calls each. */
  static void armR(int l, int trial) throws Exception {
    final Held h = new Held("codel", l);
    h.block();
    final int threads = 8, per = 100;
    final CyclicBarrier barrier = new CyclicBarrier(threads);
    final AtomicInteger maxSeen = new AtomicInteger(), acc = new AtomicInteger(),
        rej = new AtomicInteger();
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      Thread th = new Thread(() -> {
        try {
          barrier.await();
        } catch (Exception e) {
          throw new RuntimeException(e);
        }
        for (int i = 0; i < per; i++) {
          if (h.s.dispatch(new ProbeCall(new byte[S], null, null, h.ran, h.dropped))) {
            acc.incrementAndGet();
            maxSeen.accumulateAndGet(h.s.getGeneralQueueLength(), Math::max);
          } else {
            rej.incrementAndGet();
          }
        }
      }, "o42-d" + t);
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    System.out.println("O42-R L=" + l + " trial=" + trial + " " + h.desc() + " T=" + threads
      + " dispatched=" + (threads * per) + " accepted=" + acc.get() + " rejected=" + rej.get()
      + " queueLen=" + h.s.getGeneralQueueLength() + " maxSeen=" + maxSeen.get() + " callsDropped="
      + h.s.getNumGeneralCallsDropped() + " ranDuringHold=" + h.ran.get());
    h.close();
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O42-JVM pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, b) -> a + "," + b).orElse("?"));
    long t0 = System.currentTimeMillis();
    armS("W", "codel", 50); // discarded warm-up arm (A2)
    for (int c : new int[] { 250, 300, 600 }) {
      armD(c);
    }
    for (int l : new int[] { 50, 250, 300, 600 }) {
      armS("S", "codel", l);
    }
    for (int l : new int[] { 50, 250, 300, 600 }) {
      armS("SF", "fifo", l);
    }
    for (int l : new int[] { 50, 300, 600 }) {
      for (int t = 1; t <= 20; t++) {
        armR(l, t);
      }
    }
    System.out.println("O42-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
