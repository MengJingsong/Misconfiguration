/*
 * Stage-4 probe, order 54: hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.
 * Unit tier B2 as amended (A1-A3, 2026-12-08). Not upstream code. One ordered @Test so the steps run in a fixed order.
 *   W   discarded warm-up arm (L0=100, 400 x 1 MiB, drained); every baseline is taken after it (lesson of order 7).
 *   S1  default derivation: BalancedQueueRpcExecutor("default.BQ", 30, -1, null, conf, null).
 *   S2  L0 in {5, 100, 300}: new executor (handlerCount 10 -> 1 queue), not started, 400 x FatCall(1 MiB), drain.
 *   S3  online sequence on one executor with L0 = 100: a..g as filed (B2e step 3).
 *   S4  race: L0 = 50, 8 threads x 100 dispatches after a CountDownLatch, 20 repeats, fresh executor, 0-byte payload.
 * FatCall is the filed test-local CallRunner subclass holding its payload (no Mockito: it would retain arguments).
 * Heap is read TLAB-free with jcmd GC.class_histogram (live objects after a full GC; runFinalization + System.gc x2
 * first), Total bytes. Every reading is printed as one line starting "O54-"; bands are applied by analyze_unit.py.
 * -Do54.mode=instcheck runs a reduced pre-freeze instrument check with values outside the design (L0 = 3, resize 400,
 * race 2 repeats).
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestO54CallQueueLength {

  static final int MIB = 1 << 20;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final String KEY = RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH;

  /** The filed test-local call: a CallRunner (null server, null call) that holds its payload. */
  static class FatCall extends CallRunner {
    final byte[] payload;

    FatCall(int n) {
      super(null, null);
      payload = new byte[n];
    }
  }

  static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  /** Live-heap histogram of this JVM: {Total bytes, [B bytes, FatCall instances}. */
  static long[] histo(String label) throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    Process p = new ProcessBuilder(JCMD, Long.toString(pid()), "GC.class_histogram")
      .redirectErrorStream(true).start();
    long total = -1, bytesB = -1, fat = 0;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length == 3 && f[0].equals("Total")) {
          total = Long.parseLong(f[2]);
        } else if (f.length == 4 && f[3].equals("[B")) {
          bytesB = Long.parseLong(f[2]);
        } else if (f.length == 4 && f[3].endsWith("TestO54CallQueueLength$FatCall")) {
          fat = Long.parseLong(f[1]);
        }
      }
    }
    p.waitFor(60, TimeUnit.SECONDS);
    System.out.println("O54-HISTO label=" + label + " total=" + total + " bytesB=" + bytesB + " fatCalls=" + fat);
    return new long[] { total, bytesB, fat };
  }

  static Configuration conf() {
    Configuration conf = HBaseConfiguration.create();
    conf.set(RpcExecutor.CALL_QUEUE_TYPE_CONF_KEY, RpcExecutor.CALL_QUEUE_TYPE_FIFO_CONF_VALUE);
    return conf;
  }

  static String desc(BalancedQueueRpcExecutor ex) {
    return "name=" + ex.getName() + " numCallQueues=" + ex.numCallQueues + " numQueues=" + ex.getQueues().size()
      + " currentQueueLimit=" + ex.currentQueueLimit + " queueHardLimit=" + ex.queueHardLimit + " queueClass="
      + ex.getQueues().get(0).getClass().getSimpleName() + " capacity="
      + (ex.getQueues().get(0).size() + ex.getQueues().get(0).remainingCapacity());
  }

  /** Dispatch n FatCalls of size bytes from this thread; keeps no reference to rejected ones. */
  static int[] dispatch(BalancedQueueRpcExecutor ex, int n, int size) {
    int a = 0, firstFalseAt = -1;
    for (int i = 1; i <= n; i++) {
      if (ex.dispatch(new FatCall(size))) {
        a++;
      } else if (firstFalseAt < 0) {
        firstFalseAt = i;
      }
    }
    return new int[] { a, firstFalseAt };
  }

  static void drain(BalancedQueueRpcExecutor ex) {
    ex.getQueues().get(0).clear(); // simulates handlers taking the calls (filed B2c)
  }

  static void line(String tag, BalancedQueueRpcExecutor ex, int n, int[] r, long[] base, long[] h) {
    System.out.println("O54-" + tag + " " + desc(ex) + " N=" + n + " accepted=" + r[0] + " firstFalseAt=" + r[1]
      + " queueLen=" + ex.getQueueLength() + " heapDeltaB=" + (h[0] - base[0]) + " bytesBDeltaB="
      + (h[1] - base[1]) + " fatCalls=" + h[2]);
  }

  static void armW() throws Exception {
    BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 10, 100, null, conf(), null);
    long[] b = histo("W-before");
    int[] r = dispatch(ex, 400, MIB);
    long[] h = histo("W-after");
    line("W", ex, 400, r, b, h);
    drain(ex);
  }

  static void stepS1() {
    BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 30, -1, null, conf(), null);
    System.out.println("O54-S1 handlerCount=30 maxQueueLength=-1 " + desc(ex));
  }

  static void stepS2(int l0, int n) throws Exception {
    BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 10, l0, null, conf(), null);
    long[] b = histo("S2-L" + l0 + "-before");
    int[] r = dispatch(ex, n, MIB);
    long[] h = histo("S2-L" + l0 + "-after");
    line("S2 L0=" + l0, ex, n, r, b, h);
    drain(ex);
    long[] d = histo("S2-L" + l0 + "-drained");
    System.out.println("O54-S2D L0=" + l0 + " queueLen=" + ex.getQueueLength() + " drainDeltaB=" + (d[0] - b[0])
      + " fatCalls=" + d[2]);
  }

  static void resize(BalancedQueueRpcExecutor ex, Configuration c, Integer v) {
    if (v == null) {
      c.unset(KEY);
    } else {
      c.setInt(KEY, v);
    }
    ex.resizeQueues(c);
    System.out.println("O54-RESIZE set=" + (v == null ? "unset" : v.toString()) + " currentQueueLimit="
      + ex.currentQueueLimit + " queueHardLimit=" + ex.queueHardLimit);
  }

  static void stepS3(int hi) throws Exception {
    Configuration c = conf();
    BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 10, 100, null, c, null);
    long[] b = histo("S3-base");
    int[] r = dispatch(ex, 400, MIB);
    line("S3 step=a", ex, 400, r, b, histo("S3a"));
    resize(ex, c, 20);
    r = dispatch(ex, 50, MIB);
    line("S3 step=b", ex, 50, r, b, histo("S3b"));
    drain(ex);
    r = dispatch(ex, 400, MIB);
    line("S3 step=c", ex, 400, r, b, histo("S3c"));
    resize(ex, c, hi);
    r = dispatch(ex, 400, MIB);
    line("S3 step=d", ex, 400, r, b, histo("S3d"));
    resize(ex, c, 240);
    r = dispatch(ex, 400, MIB);
    line("S3 step=e", ex, 400, r, b, histo("S3e"));
    resize(ex, c, null);
    System.out.println("O54-S3 step=f currentQueueLimit=" + ex.currentQueueLimit + " queueLen=" + ex.getQueueLength());
    resize(ex, c, 0);
    drain(ex);
    r = dispatch(ex, 10, MIB);
    line("S3 step=g", ex, 10, r, b, histo("S3g"));
  }

  static void stepS4(int reps) throws Exception {
    final int threads = 8, per = 100;
    int min = Integer.MAX_VALUE, max = -1;
    StringBuilder acc = new StringBuilder();
    for (int rep = 1; rep <= reps; rep++) {
      final BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 10, 50, null, conf(), null);
      final AtomicInteger a = new AtomicInteger();
      final CountDownLatch go = new CountDownLatch(1);
      List<Thread> ts = new ArrayList<>();
      for (int t = 0; t < threads; t++) {
        Thread th = new Thread(() -> {
          try {
            go.await();
          } catch (InterruptedException e) {
            throw new RuntimeException(e);
          }
          for (int i = 0; i < per; i++) {
            if (ex.dispatch(new FatCall(0))) {
              a.incrementAndGet();
            }
          }
        }, "o54-d" + t);
        ts.add(th);
        th.start();
      }
      go.countDown();
      for (Thread th : ts) {
        th.join();
      }
      int ql = ex.getQueueLength();
      System.out.println("O54-S4 rep=" + rep + " L0=50 T=8 N=800 accepted=" + a.get() + " queueLen=" + ql);
      min = Math.min(min, ql);
      max = Math.max(max, ql);
      acc.append(rep == 1 ? "" : ",").append(ql);
    }
    System.out.println("O54-S4SUM repeats=" + reps + " minQueueLen=" + min + " maxQueueLen=" + max + " queueLens=["
      + acc + "]");
  }

  @Test
  public void testAll() throws Exception {
    boolean inst = "instcheck".equals(System.getProperty("o54.mode"));
    System.out.println("O54-JVM mode=" + (inst ? "instcheck" : "run") + " pid=" + pid() + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments()
      + " gc=" + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((x, y) -> x + "," + y).orElse("?"));
    long t0 = System.currentTimeMillis();
    if (inst) {
      stepS1();
      stepS2(3, 10);
      Configuration c = conf();
      BalancedQueueRpcExecutor ex = new BalancedQueueRpcExecutor("default.BQ", 10, 3, null, c, null);
      resize(ex, c, 400);
      stepS4(2);
    } else {
      armW();
      stepS1();
      for (int l0 : new int[] { 5, 100, 300 }) {
        stepS2(l0, 400);
      }
      stepS3(400);
      stepS4(20);
    }
    System.out.println("O54-END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
