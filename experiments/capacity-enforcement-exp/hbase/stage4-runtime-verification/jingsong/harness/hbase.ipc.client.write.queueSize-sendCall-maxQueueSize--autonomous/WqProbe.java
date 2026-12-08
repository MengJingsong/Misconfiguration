/*
 * Stage-4 harness, case hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous (cluster tier B3, as amended
 * A7-A13, 2026-12-08). Standalone client against a pseudo-distributed HBase 2.6.7 (one RegionServer).
 * Usage: java ... WqProbe <K> <S> <mode: burst|stall|pre> <P issuing threads> [rsPid]
 * Every system property starting with "hbase." is copied into the client Configuration.
 * Output lines: ENV, WARMUP, BASELINE, WRITERS, SAMPLE, STALLSUM, LIVE, ISSUED, FAIL, DONE.
 */
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.AsyncTable;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;

public class WqProbe {
  static final double MiB = 1024.0 * 1024.0;
  static final long T0 = System.nanoTime();
  static final AtomicInteger outstanding = new AtomicInteger();
  static final AtomicInteger peak = new AtomicInteger();
  static final AtomicInteger ok = new AtomicInteger(), fail = new AtomicInteger();
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");

  static synchronized void p(String s) {
    System.out.printf("[%8.3f] %s%n", (System.nanoTime() - T0) / 1e9, s);
    System.out.flush();
  }

  static long used() {
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static long gcUsed() throws InterruptedException {
    System.runFinalization();
    System.gc();
    System.gc();
    Thread.sleep(500);
    return used();
  }

  static void put(AsyncTable<?> t, String row, int s) {
    byte[] v = new byte[s];
    ThreadLocalRandom.current().nextBytes(v);
    int o = outstanding.incrementAndGet();
    peak.accumulateAndGet(o, Math::max);
    CompletableFuture<Void> f = t.put(new Put(Bytes.toBytes(row)).addColumn(F, Q, v));
    f.whenComplete((r, e) -> {
      outstanding.decrementAndGet();
      if (e != null) {
        fail.incrementAndGet();
        p("FAIL " + e);
      } else {
        ok.incrementAndGet();
      }
    });
  }

  static void issue(AsyncTable<?> t, String prefix, int k, int s, int pThreads) throws InterruptedException {
    Thread[] th = new Thread[pThreads];
    int per = k / pThreads;
    for (int i = 0; i < pThreads; i++) {
      final int base = i * per;
      th[i] = new Thread(() -> {
        for (int j = 0; j < per; j++) {
          put(t, String.format("%s%08d", prefix, base + j), s);
        }
      }, "wq-issuer-" + i);
    }
    for (Thread x : th) {
      x.start();
    }
    for (Thread x : th) {
      x.join();
    }
  }

  static void waitAll(long maxMs) throws InterruptedException {
    long end = System.currentTimeMillis() + maxMs;
    while (outstanding.get() > 0 && System.currentTimeMillis() < end) {
      Thread.sleep(50);
    }
  }

  static List<String> writers(ThreadMXBean tmx) {
    List<String> w = new ArrayList<>();
    for (ThreadInfo ti : tmx.getThreadInfo(tmx.getAllThreadIds(), 4)) {
      if (ti != null && ti.getThreadName().endsWith(" - writer")) {
        StackTraceElement[] st = ti.getStackTrace();
        StringBuilder top = new StringBuilder();
        for (int i = 0; i < Math.min(4, st.length); i++) {
          top.append(st[i].getClassName().replaceAll(".*\\.", "")).append('.').append(st[i].getMethodName())
            .append(i + 1 < Math.min(4, st.length) ? "<" : "");
        }
        w.add(ti.getThreadName() + " state=" + ti.getThreadState() + " top=" + top);
      }
    }
    return w;
  }

  static void live(String tag) throws InterruptedException {
    int ob = outstanding.get();
    long h = gcUsed();
    int oa = outstanding.get();
    p(String.format("LIVE %s outstandingBefore=%d heapUsedAfterGC=%d heapMiB=%.3f outstandingAfter=%d", tag, ob, h,
      h / MiB, oa));
  }

  public static void main(String[] a) throws Exception {
    int k = Integer.parseInt(a[0]), s = Integer.parseInt(a[1]);
    String mode = a[2];
    int pThreads = Integer.parseInt(a[3]);
    String rsPid = a.length > 4 ? a[4] : null;
    Configuration conf = HBaseConfiguration.create();
    for (Map.Entry<Object, Object> e : System.getProperties().entrySet()) {
      String n = e.getKey().toString();
      if (n.startsWith("hbase.")) {
        conf.set(n, e.getValue().toString());
      }
    }
    ThreadMXBean tmx = ManagementFactory.getThreadMXBean();
    p("ENV java=" + System.getProperty("java.version") + " maxHeap=" + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    p("ENV conf rpc.client.impl=" + conf.get("hbase.rpc.client.impl") + " specificThreadForWriting="
      + conf.get("hbase.ipc.client.specificThreadForWriting") + " write.queueSize="
      + conf.get("hbase.ipc.client.write.queueSize") + " perserver.requests.threshold="
      + conf.get("hbase.client.perserver.requests.threshold") + " K=" + k + " S=" + s + " mode=" + mode + " P="
      + pThreads);
    AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get();
    AsyncTable<?> t = conn.getTable(TableName.valueOf("wq"));
    t.put(new Put(Bytes.toBytes("warm")).addColumn(F, Q, new byte[16])).get();
    // discarded warm-up arm (A12): same issuing shape, 500 puts, waited
    issue(t, "w", 500, s, pThreads);
    waitAll(600_000);
    p("WARMUP ok=" + ok.get() + " fail=" + fail.get() + " outstanding=" + outstanding.get());
    ok.set(0);
    fail.set(0);
    peak.set(0);
    long base = gcUsed();
    p(String.format("BASELINE heapUsed=%d heapMiB=%.3f", base, base / MiB));
    List<String> w = writers(tmx);
    p("WRITERS n=" + w.size() + " " + w);
    if (mode.equals("pre")) {
      p("DONE pre");
      conn.close();
      System.exit(0);
    }
    ScheduledExecutorService ses = Executors.newScheduledThreadPool(2, r -> {
      Thread th = new Thread(r, "wq-sampler");
      th.setDaemon(true);
      return th;
    });
    ses.scheduleAtFixedRate(() -> p(String.format("SAMPLE outstanding=%d heapUsedMiB=%.1f", outstanding.get(),
      used() / MiB)), 0, 100, TimeUnit.MILLISECONDS);
    if (mode.equals("stall")) {
      new ProcessBuilder("kill", "-STOP", rsPid).inheritIO().start().waitFor();
      p("SIGNAL STOP " + rsPid);
      ses.schedule(() -> {
        try {
          int blocked = 0, issuers = 0;
          StringBuilder states = new StringBuilder();
          for (ThreadInfo ti : tmx.getThreadInfo(tmx.getAllThreadIds())) {
            if (ti == null) {
              continue;
            }
            if (ti.getThreadState() == Thread.State.BLOCKED && ti.getLockName() != null
              && ti.getLockName().contains("BlockingRpcConnection")) {
              blocked++;
              states.append(ti.getThreadName()).append(',');
            }
            if (ti.getThreadName().startsWith("wq-issuer-")) {
              issuers++;
            }
          }
          p("STALLSUM blockedOnBlockingRpcConnection=" + blocked + " liveIssuers=" + issuers + " blockedThreads=["
            + states + "]");
          p("STALLSUM writers=" + writers(tmx));
          live("stall-t10");
        } catch (Exception e) {
          p("STALLSUM error " + e);
        }
      }, 10, TimeUnit.SECONDS);
      ses.schedule(() -> {
        try {
          new ProcessBuilder("kill", "-CONT", rsPid).inheritIO().start().waitFor();
          p("SIGNAL CONT " + rsPid);
        } catch (Exception e) {
          p("SIGNAL CONT error " + e);
        }
      }, 20, TimeUnit.SECONDS);
    }
    issue(t, "r", k, s, pThreads);
    p("ISSUED peakOutstanding=" + peak.get() + " outstanding=" + outstanding.get());
    if (!mode.equals("stall")) {
      live("issued");
    }
    waitAll(1_500_000);
    Thread.sleep(200);
    p("DONE ok=" + ok.get() + " fail=" + fail.get() + " peakOutstanding=" + peak.get() + " outstanding="
      + outstanding.get());
    ses.shutdownNow();
    conn.close();
    System.exit(0);
  }
}
