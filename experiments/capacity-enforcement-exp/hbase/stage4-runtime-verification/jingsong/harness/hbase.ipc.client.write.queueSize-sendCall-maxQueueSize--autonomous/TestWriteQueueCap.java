/*
 * Stage-4 harness, case hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous (unit tier B2, as amended
 * A1-A6, 2026-12-08). Not upstream. Copied into hbase-client/src/test/java/org/apache/hadoop/hbase/ipc/ of a per-case
 * source copy (package org.apache.hadoop.hbase.ipc for the package-private BlockingRpcClient(Configuration) and
 * AbstractRpcClient.getConnections()). The peer is a plain ServerSocket in this JVM (DRAIN: read and discard, never
 * reply; STALL: accept, never read). Prints ENV / RUN / RESULT lines to stdout and to target/wq-readings.txt.
 * Asserts nothing about the predictions; the conclusion is drawn from the RESULT lines.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.FileWriter;
import java.io.IOException;
import java.io.InputStream;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.lang.reflect.Field;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Random;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CellUtil;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoResponseProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestRpcServiceProtos.TestProtobufRpcProto;

@Tag(ClientTests.TAG)
@Tag(MediumTests.TAG)
public class TestWriteQueueCap {

  static final int S = 16 * 1024;
  static final int K = 6400;
  static final int MAX = Integer.MAX_VALUE;
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] QUAL = Bytes.toBytes("q");
  static final double MiB = 1024.0 * 1024.0;

  static PrintWriter file;

  static synchronized void out(String s) {
    System.out.println(s);
    file.println(s);
    file.flush();
  }

  // ---------------------------------------------------------------- peer
  static final class Peer {
    final boolean drain;
    final ServerSocket ss;
    final List<Socket> socks = new CopyOnWriteArrayList<>();
    final List<Thread> threads = new CopyOnWriteArrayList<>();
    final AtomicLong bytesRead = new AtomicLong();
    volatile boolean closed;

    Peer(boolean drain) throws IOException {
      this.drain = drain;
      ss = new ServerSocket(0, 50, InetAddress.getLoopbackAddress());
      Thread acc = new Thread(() -> {
        while (!closed) {
          try {
            Socket s = ss.accept();
            socks.add(s);
            if (drain) {
              Thread r = new Thread(() -> {
                byte[] buf = new byte[65536];
                try (InputStream in = s.getInputStream()) {
                  int n;
                  while ((n = in.read(buf)) >= 0) {
                    bytesRead.addAndGet(n);
                  }
                } catch (IOException e) {
                  // closed
                }
              }, "peer-drain");
              r.setDaemon(true);
              threads.add(r);
              r.start();
            }
          } catch (IOException e) {
            return;
          }
        }
      }, "peer-accept");
      acc.setDaemon(true);
      threads.add(acc);
      acc.start();
    }

    int port() {
      return ss.getLocalPort();
    }

    void close() {
      closed = true;
      for (Socket s : socks) {
        try {
          s.close();
        } catch (IOException e) {
          // ignore
        }
      }
      try {
        ss.close();
      } catch (IOException e) {
        // ignore
      }
    }

    void join() throws InterruptedException {
      for (Thread t : threads) {
        t.join(10000);
      }
    }
  }

  // ---------------------------------------------------------------- reflection
  static final Field CALL_SENDER, CALLS, CALLS_TO_WRITE, DEQUE_ELEMENTS;
  static {
    try {
      CALL_SENDER = BlockingRpcConnection.class.getDeclaredField("callSender");
      CALL_SENDER.setAccessible(true);
      CALLS = BlockingRpcConnection.class.getDeclaredField("calls");
      CALLS.setAccessible(true);
      Class<?> cs = null;
      for (Class<?> c : BlockingRpcConnection.class.getDeclaredClasses()) {
        if (c.getSimpleName().equals("CallSender")) {
          cs = c;
        }
      }
      CALLS_TO_WRITE = cs.getDeclaredField("callsToWrite");
      CALLS_TO_WRITE.setAccessible(true);
      DEQUE_ELEMENTS = ArrayDeque.class.getDeclaredField("elements");
      DEQUE_ELEMENTS.setAccessible(true);
    } catch (Exception e) {
      throw new ExceptionInInitializerError(e);
    }
  }

  static BlockingRpcConnection conn(BlockingRpcClient c) {
    List<BlockingRpcConnection> v = c.getConnections().values();
    return v.isEmpty() ? null : v.get(0);
  }

  static Queue<?> queue(BlockingRpcConnection c) throws Exception {
    return (Queue<?>) CALLS_TO_WRITE.get(CALL_SENDER.get(c));
  }

  static Map<?, ?> calls(BlockingRpcConnection c) throws Exception {
    return (Map<?, ?>) CALLS.get(c);
  }

  static int dequeCapacity(BlockingRpcConnection c) throws Exception {
    return ((Object[]) DEQUE_ELEMENTS.get(queue(c))).length;
  }

  // ---------------------------------------------------------------- heap
  static long heapAfterGc() throws InterruptedException {
    System.runFinalization();
    System.gc();
    System.gc();
    Thread.sleep(500);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  // ---------------------------------------------------------------- one run
  static final class Run {
    final String rep, scen;
    final int q, p, t, k;

    Run(String rep, String scen, int q, int p, int t, int k) {
      this.rep = rep;
      this.scen = scen;
      this.q = q;
      this.p = p;
      this.t = t;
      this.k = k;
    }
  }

  static void classify(Throwable e, AtomicInteger rejectQ, AtomicInteger rejectT, AtomicInteger other,
    AtomicInteger maxQInMsg, List<String> otherSamples) {
    for (Throwable c = e; c != null; c = c.getCause()) {
      if (c instanceof ServerTooBusyException) {
        rejectT.incrementAndGet();
        return;
      }
      String m = c.getMessage();
      if (m != null && m.contains("to the write queue")) {
        rejectQ.incrementAndGet();
        int i = m.indexOf("callsToWrite.size()=");
        if (i >= 0) {
          int j = i + "callsToWrite.size()=".length(), k = j;
          while (k < m.length() && Character.isDigit(m.charAt(k))) {
            k++;
          }
          int n = Integer.parseInt(m.substring(j, k));
          maxQInMsg.accumulateAndGet(n, Math::max);
        }
        return;
      }
    }
    other.incrementAndGet();
    if (otherSamples.size() < 3) {
      otherSamples.add(String.valueOf(e));
    }
  }

  static void runOne(Run r) throws Exception {
    boolean stall = r.scen.equals("STALL");
    boolean pre = r.scen.equals("PRE");
    Peer peer = new Peer(!stall);
    Configuration conf = HBaseConfiguration.create();
    conf.setBoolean("hbase.ipc.client.specificThreadForWriting", true);
    conf.setInt("hbase.ipc.client.write.queueSize", r.q);
    if (r.t != MAX) {
      conf.setInt("hbase.client.perserver.requests.threshold", r.t);
    }
    if (stall) {
      conf.setInt("hbase.ipc.client.socket.timeout.write", 15000);
    }
    ThreadMXBean tmx = ManagementFactory.getThreadMXBean();
    long h0 = heapAfterGc();
    long tStart = System.nanoTime();
    BlockingRpcClient client = new BlockingRpcClient(conf);
    TestProtobufRpcProto.Interface stub = TestProtobufRpcProto.newStub(client.createRpcChannel(
      ServerName.valueOf("127.0.0.1", peer.port(), 1L), User.getCurrent(), 0));
    AtomicInteger rejectQ = new AtomicInteger(), rejectT = new AtomicInteger(),
      other = new AtomicInteger(), ok = new AtomicInteger(), maxQInMsg = new AtomicInteger(-1);
    List<String> otherSamples = new CopyOnWriteArrayList<>();
    String result;
    if (pre) {
      HBaseRpcControllerImpl hrc = new HBaseRpcControllerImpl();
      stub.echo(hrc, EchoRequestProto.newBuilder().setMessage("x").build(), resp -> {
        if (hrc.failed()) {
          classify(hrc.getFailed(), rejectQ, rejectT, other, maxQInMsg, otherSamples);
        } else {
          ok.incrementAndGet();
        }
      });
      BlockingRpcConnection c = conn(client);
      for (int i = 0; i < 200 && calls(c).size() < 1; i++) {
        Thread.sleep(10);
      }
      int writers = 0;
      for (ThreadInfo ti : tmx.getThreadInfo(tmx.getAllThreadIds())) {
        if (ti != null && ti.getThreadName().endsWith(" - writer")) {
          writers++;
        }
      }
      int cap = dequeCapacity(c);
      int callsN = calls(c).size();
      long h1 = heapAfterGc();
      result = String.format("RESULT rep=%s scen=PRE Q=%d T=- P=- K=1 S=0 rejectQ=%d rejectT=%d other=%d "
        + "finalCalls=%d dequeCap=%d writerThreads=%d h0=%d h1=%d dHeapMiB=%.3f", r.rep, r.q, rejectQ.get(),
        rejectT.get(), other.get(), callsN, cap, writers, h0, h1, (h1 - h0) / MiB);
    } else {
      // producers
      final int perProducer = r.k / r.p;
      Thread[] prod = new Thread[r.p];
      for (int pi = 0; pi < r.p; pi++) {
        final int base = pi * perProducer;
        prod[pi] = new Thread(() -> {
          for (int i = 0; i < perProducer; i++) {
            KeyValue kv = new KeyValue(Bytes.toBytes(base + i), F, QUAL, new byte[S]);
            HBaseRpcControllerImpl hrc =
              new HBaseRpcControllerImpl(CellUtil.createCellScanner(Arrays.<Cell> asList(kv)));
            kv = null;
            stub.echo(hrc, EchoRequestProto.newBuilder().setMessage("x").build(),
              (EchoResponseProto resp) -> {
                if (hrc.failed()) {
                  classify(hrc.getFailed(), rejectQ, rejectT, other, maxQInMsg, otherSamples);
                } else {
                  ok.incrementAndGet();
                }
              });
          }
        }, "wq-producer-" + pi);
      }
      // sampler: synchronized reads of callsToWrite.size() (A2), calls.size() unsynchronized (ConcurrentHashMap)
      AtomicInteger peakQueue = new AtomicInteger(0), peakCalls = new AtomicInteger(0);
      AtomicLong samples = new AtomicLong();
      final boolean[] stop = { false };
      Thread sampler = new Thread(() -> {
        try {
          BlockingRpcConnection c = null;
          while (!stop[0]) {
            if (c == null) {
              c = conn(client);
              if (c == null) {
                LockSupport.parkNanos(20_000);
                continue;
              }
            }
            Queue<?> q = queue(c);
            Map<?, ?> m = calls(c);
            int qs;
            synchronized (c) {
              qs = q.size();
            }
            peakQueue.accumulateAndGet(qs, Math::max);
            peakCalls.accumulateAndGet(m.size(), Math::max);
            samples.incrementAndGet();
            LockSupport.parkNanos(20_000);
          }
        } catch (Exception e) {
          out("SAMPLER_ERROR " + e);
        }
      }, "wq-sampler");
      sampler.setDaemon(true);
      sampler.start();
      for (Thread t : prod) {
        t.start();
      }
      BlockingRpcConnection c = null;
      int finalCalls, queueNow, blocked = 0, alive = 0;
      String writerState = "?";
      long stallDetectMs = -1;
      long h1;
      if (!stall) {
        for (Thread t : prod) {
          t.join();
        }
        c = conn(client);
        // wait for the queue to drain and calls.size() to be stable for 1 s
        int last = -1;
        long stableSince = System.nanoTime();
        for (int i = 0; i < 600; i++) {
          int qs;
          synchronized (c) {
            qs = queue(c).size();
          }
          int cs = calls(c).size();
          if (qs != 0 || cs != last) {
            last = cs;
            stableSince = System.nanoTime();
          } else if (System.nanoTime() - stableSince > 1_000_000_000L) {
            break;
          }
          Thread.sleep(50);
        }
        synchronized (c) {
          queueNow = queue(c).size();
        }
        finalCalls = calls(c).size();
        String[] ws = writerInfo(tmx);
        writerState = ws[0];
        h1 = heapAfterGc();
      } else {
        // STALL: wait until every live producer is BLOCKED on the connection monitor, then 5 s
        long deadline = System.nanoTime() + 30_000_000_000L;
        long t0 = System.nanoTime();
        int consec = 0;
        while (System.nanoTime() < deadline) {
          int a = 0, b = 0;
          for (Thread t : prod) {
            if (t.isAlive()) {
              a++;
              ThreadInfo ti = tmx.getThreadInfo(t.getId());
              if (ti != null && ti.getThreadState() == Thread.State.BLOCKED && ti.getLockName() != null
                && ti.getLockName().contains("BlockingRpcConnection")) {
                b++;
              }
            }
          }
          consec = (a == 0 || a == b) ? consec + 1 : 0;
          if (consec >= 5) { // 5 consecutive polls (~100 ms) with every live producer BLOCKED
            stallDetectMs = (System.nanoTime() - t0) / 1_000_000L;
            break;
          }
          Thread.sleep(20);
        }
        Thread.sleep(5000);
        c = conn(client);
        for (Thread t : prod) {
          if (t.isAlive()) {
            alive++;
            ThreadInfo ti = tmx.getThreadInfo(t.getId());
            if (ti != null && ti.getThreadState() == Thread.State.BLOCKED && ti.getLockName() != null
              && ti.getLockName().contains("BlockingRpcConnection")) {
              blocked++;
            }
          }
        }
        String[] ws = writerInfo(tmx);
        writerState = ws[0] + "@" + ws[1];
        queueNow = queue(c).size(); // unsynchronized: quiescent (writer blocked in write, producers BLOCKED)
        finalCalls = calls(c).size();
        h1 = heapAfterGc();
      }
      int cap = dequeCapacity(c);
      int rq = rejectQ.get(), rt = rejectT.get(), ot = other.get();
      result = String.format("RESULT rep=%s scen=%s Q=%d T=%s P=%d K=%d S=%d rejectQ=%d rejectT=%d other=%d ok=%d "
        + "A=%d peakQueue=%d maxQueueInRejectMsg=%d queueAtMeasure=%d peakCalls=%d finalCalls=%d dequeCap=%d "
        + "blocked=%d alive=%d stallDetectMs=%d writerState=%s samples=%d h0=%d h1=%d dHeapMiB=%.3f elapsedMs=%d",
        r.rep, r.scen, r.q, r.t == MAX ? "MAX" : String.valueOf(r.t), r.p, r.k, S, rq, rt, ot, ok.get(),
        r.k - rq - rt, peakQueue.get(), maxQInMsg.get(), queueNow, peakCalls.get(), finalCalls, cap, blocked,
        alive, stallDetectMs, writerState, samples.get(), h0, h1, (h1 - h0) / MiB,
        (System.nanoTime() - tStart) / 1_000_000L);
      if (!otherSamples.isEmpty()) {
        out("OTHER rep=" + r.rep + " scen=" + r.scen + " Q=" + r.q + " " + otherSamples);
      }
      // teardown: peer sockets first (unblocks a writer stuck in STALL), then producers, client, sampler
      peer.close();
      for (Thread t : prod) {
        t.join(120000);
        if (t.isAlive()) {
          out("WARN producer still alive " + t.getName());
        }
      }
      stop[0] = true;
      client.close();
      sampler.join(10000);
    }
    if (pre) {
      peer.close();
      client.close();
    }
    peer.join();
    out(result);
  }

  static String[] writerInfo(ThreadMXBean tmx) {
    for (ThreadInfo ti : tmx.getThreadInfo(tmx.getAllThreadIds(), 3)) {
      if (ti != null && ti.getThreadName().endsWith(" - writer")) {
        StackTraceElement[] st = ti.getStackTrace();
        String top = st.length > 0 ? st[0].getClassName() + "." + st[0].getMethodName() : "-";
        return new String[] { ti.getThreadState().toString(), top };
      }
    }
    return new String[] { "none", "-" };
  }

  @Test
  public void matrix() throws Exception {
    file = new PrintWriter(new FileWriter("target/wq-readings.txt", true));
    Runtime rt = Runtime.getRuntime();
    String oops = "?";
    try {
      com.sun.management.HotSpotDiagnosticMXBean hs =
        ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class);
      oops = hs.getVMOption("UseCompressedOops").getValue();
    } catch (Throwable e) {
      oops = "unknown:" + e;
    }
    StringBuilder gcs = new StringBuilder();
    ManagementFactory.getGarbageCollectorMXBeans().forEach(g -> gcs.append(g.getName()).append(','));
    out("ENV java=" + System.getProperty("java.version") + " vm=" + System.getProperty("java.vm.name")
      + " maxHeap=" + rt.maxMemory() + " compressedOops=" + oops + " gc=" + gcs + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    // discarded warm-up arm (A3): same workload shape, small
    out("WARMUP start");
    runOne(new Run("warmup", "DRAIN", 1000, 64, MAX, 640));
    runOne(new Run("warmup", "PRE", 1000, 0, MAX, 1));
    runOne(new Run("warmup", "STALL", 1000, 64, MAX, 640));
    out("WARMUP end");
    for (int rep = 1; rep <= 3; rep++) {
      List<Run> runs = new ArrayList<>();
      for (int q : new int[] { 16, 1000, 100000 }) {
        for (int p : new int[] { 1, 64 }) {
          runs.add(new Run("r" + rep, "DRAIN", q, p, MAX, K));
        }
        runs.add(new Run("r" + rep, "STALL", q, 64, MAX, K));
      }
      runs.add(new Run("r" + rep, "CTRL", 1000, 64, 64, K));
      runs.add(new Run("r" + rep, "KSCALE", 1000, 64, MAX, K / 2));
      runs.add(new Run("r" + rep, "PRE", 1000, 0, MAX, 1));
      runs.add(new Run("r" + rep, "PRE", 10_000_000, 0, MAX, 1));
      Collections.shuffle(runs, new Random(20261208L + rep));
      StringBuilder order = new StringBuilder();
      for (Run r : runs) {
        order.append(r.scen).append(':').append(r.q).append(':').append(r.p).append(' ');
      }
      out("ORDER rep=" + rep + " " + order);
      for (Run r : runs) {
        out("RUN start rep=" + r.rep + " scen=" + r.scen + " Q=" + r.q + " P=" + r.p + " K=" + r.k);
        runOne(r);
      }
    }
    out("MATRIX done");
    file.close();
  }
}
