/*
 * Stage-4 probe, order 44: hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.
 * Unit tier B2 as amended (A1-A3). Not upstream code. One ordered @Test so the arms run in a fixed order:
 *   W    discarded warm-up arm (the U workload at L=10); every baseline is taken after it;
 *   U    FifoRpcScheduler(conf, H=2), both handlers blocked on a latch, N=400 sequential dispatch attempts of a
 *        CallRunner that holds a 1 MiB payload, for L in {1, 10, default (key unset -> 2 x 10 = 20), 50, 200, 1000};
 *        live heap (jcmd GC.class_histogram Total) at base (after start, before the first dispatch), hold and release;
 *   UC   concurrent dispatch: L=50, 16 threads x 25 attempts after a barrier (no-overshoot check);
 *   U0   L=0: start() must throw IllegalArgumentException (recorded only, A3).
 * The test keeps no reference to any task (rejected tasks are garbage at once). Each task is an anonymous CallRunner
 * subclass built with new CallRunner(null, null): the null server skips addCallSize (CallRunner.java:68).
 * Every reading is printed as one "O44-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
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
public class TestFifoQueueLengthHeap {

  static final int MIB = 1 << 20;
  static final int N = 400;
  static final int H = 2;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";

  static final RpcScheduler.Context CONTEXT = new RpcScheduler.Context() {
    @Override
    public InetSocketAddress getListenerAddress() {
      return InetSocketAddress.createUnresolved("127.0.0.1", 1000);
    }
  };

  /** A task that holds a 1 MiB payload (as a ServerCall holds its request frame) and blocks on the gate. */
  static CallRunner task(final CountDownLatch gate, final int size) {
    return new CallRunner(null, null) {
      @SuppressWarnings("unused")
      final byte[] payload = new byte[size];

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
    System.out.println("O44-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB);
    return new long[] { total, bytesB };
  }

  static Configuration conf(int maxLen) {
    Configuration conf = HBaseConfiguration.create();
    if (maxLen >= 0) {
      conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, maxLen);
    }
    return conf;
  }

  /** One U arm (also the warm-up W). maxLen < 0 means the key is left unset (default). */
  static void armU(String tag, int maxLen) throws Exception {
    String name = maxLen < 0 ? "default" : Integer.toString(maxLen);
    FifoRpcScheduler s = new FifoRpcScheduler(conf(maxLen), H);
    s.init(CONTEXT);
    s.start();
    CountDownLatch gate = new CountDownLatch(1);
    long[] base = histo(tag + "-L" + name + "-base");
    int acc = 0, rej = 0;
    for (int i = 0; i < N; i++) {
      if (s.dispatch(task(gate, MIB))) {
        acc++;
      } else {
        rej++;
      }
    }
    Thread.sleep(500); // let the 2 handlers pick up their first tasks
    int qs = s.queueSize.get(), eq = s.getGeneralQueueLength(), act = s.getActiveRpcHandlerCount();
    long[] hold = histo(tag + "-L" + name + "-hold");
    int qsAfterHisto = s.queueSize.get();
    gate.countDown();
    long t0 = System.currentTimeMillis();
    while (s.queueSize.get() > 0 && System.currentTimeMillis() - t0 < 30000) {
      Thread.sleep(50);
    }
    int qsRel = s.queueSize.get();
    long[] rel = histo(tag + "-L" + name + "-release");
    System.out.println("O44-" + tag + " L=" + name + " maxQueueLength=" + s.maxQueueLength + " handlers=" + H
      + " offered=" + N + " accepted=" + acc + " rejected=" + rej + " queueSize=" + qs + " execQueue=" + eq
      + " active=" + act + " queueSizeAfterHisto=" + qsAfterHisto + " payloadHeldB=" + ((long) acc * MIB)
      + " heldB=" + (hold[0] - base[0]) + " heldBytesB=" + (hold[1] - base[1]) + " queueSizeAfterRelease=" + qsRel
      + " releasedB=" + (rel[0] - base[0]) + " releasedBytesB=" + (rel[1] - base[1]));
    s.stop();
  }

  /** UC: 16 threads x 25 attempts after a barrier at L=50; payload 1 MiB. */
  static void armUC(int maxLen) throws Exception {
    final FifoRpcScheduler s = new FifoRpcScheduler(conf(maxLen), H);
    s.init(CONTEXT);
    s.start();
    final CountDownLatch gate = new CountDownLatch(1);
    final int threads = 16, per = 25;
    final CyclicBarrier barrier = new CyclicBarrier(threads);
    final AtomicInteger acc = new AtomicInteger(), rej = new AtomicInteger(), maxSeen = new AtomicInteger();
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < threads; t++) {
      Thread th = new Thread(() -> {
        try {
          barrier.await();
        } catch (Exception e) {
          throw new RuntimeException(e);
        }
        for (int i = 0; i < per; i++) {
          if (s.dispatch(task(gate, MIB))) {
            acc.incrementAndGet();
          } else {
            rej.incrementAndGet();
          }
          maxSeen.accumulateAndGet(s.queueSize.get(), Math::max);
        }
      }, "o44-d" + t);
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    Thread.sleep(500);
    System.out.println("O44-UC L=" + maxLen + " threads=" + threads + " offered=" + (threads * per) + " accepted="
      + acc.get() + " rejected=" + rej.get() + " queueSize=" + s.queueSize.get() + " execQueue="
      + s.getGeneralQueueLength() + " active=" + s.getActiveRpcHandlerCount() + " maxTransientQueueSize="
      + maxSeen.get());
    gate.countDown();
    long t0 = System.currentTimeMillis();
    while (s.queueSize.get() > 0 && System.currentTimeMillis() - t0 < 30000) {
      Thread.sleep(50);
    }
    s.stop();
  }

  static void armU0() {
    FifoRpcScheduler s = new FifoRpcScheduler(conf(0), H);
    s.init(CONTEXT);
    String outcome;
    try {
      s.start();
      int acc = 0;
      CountDownLatch gate = new CountDownLatch(1);
      for (int i = 0; i < N; i++) {
        if (s.dispatch(task(gate, 1024))) {
          acc++;
        }
      }
      gate.countDown();
      outcome = "started accepted=" + acc;
      s.stop();
    } catch (Throwable t) {
      outcome = "threw " + t.getClass().getName() + ": " + t.getMessage();
    }
    System.out.println("O44-U0 L=0 start=" + outcome.replace('\n', ' '));
  }

  @Test
  public void testAll() throws Exception {
    System.out.println("O44-JVM pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, b) -> a + "," + b).orElse("?"));
    long t0 = System.currentTimeMillis();
    armU("W", 10); // discarded warm-up arm
    for (int l : new int[] { 1, 10, -1, 50, 200, 1000 }) {
      armU("U", l);
    }
    armUC(50);
    armU0();
    System.out.println("O44-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
