/*
 * Stage-4 harness, case hbase.client.write.buffer-mutate-writeBufferSize--autonomous (cluster tier B3, as amended A5-A7).
 * Usage: java <B3a flags> -cp "$(hbase classpath):<dir>" WbProbe <async|sync|async-live> <X> <N> <rsPid>
 * Keeps no references to Puts or futures. Prints RESULT key=value lines and "MEASURE <pid>" at point P.
 */
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncBufferedMutator;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class WbProbe {
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final long T0 = System.nanoTime();

  static void out(String s) {
    System.out.println(String.format("[%8.3f] %s", (System.nanoTime() - T0) / 1e9, s));
    System.out.flush();
  }

  static long heapAfterGc() throws InterruptedException {
    System.gc();
    System.gc();
    Thread.sleep(500);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static Put put(long i, Random r) {
    byte[] v = new byte[1024];
    r.nextBytes(v);
    return new Put(Bytes.toBytes(i)).addColumn(F, Q, v);
  }

  static void signal(String sig, String pid) throws Exception {
    int rc = new ProcessBuilder("kill", "-" + sig, pid).inheritIO().start().waitFor();
    out("SIGNAL " + sig + " " + pid + " rc=" + rc);
  }

  static long buffered(Object m) {
    try {
      Field f = m.getClass().getDeclaredField("bufferedSize");
      f.setAccessible(true);
      Field l = m.getClass().getDeclaredField("lock");
      l.setAccessible(true);
      ReentrantLock lock = (ReentrantLock) l.get(m);
      lock.lock();
      try {
        return f.getLong(m);
      } finally {
        lock.unlock();
      }
    } catch (Exception e) {
      out("bufferedSize reflection failed: " + e);
      return -1;
    }
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    long x = Long.parseLong(a[1]);
    int n = Integer.parseInt(a[2]);
    String rs = a[3];
    boolean pause = !mode.equals("async-live");
    String self = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    out("RESULT mode=" + mode + " X=" + x + " N=" + n + " rsPid=" + rs + " pid=" + self + " maxMemory="
      + Runtime.getRuntime().maxMemory() + " inputArgs="
      + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_'));
    Configuration conf = HBaseConfiguration.create();
    conf.setLong("hbase.client.write.buffer", x);
    TableName tn = TableName.valueOf("wb");
    long h = put(0, new Random(1)).heapSize();
    long sumH = (long) n * h;
    out("RESULT h=" + h + " sumH=" + sumH);
    Random rnd = new Random(42);
    if (mode.startsWith("async")) {
      AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get();
      conn.getTable(tn).put(new Put(Bytes.toBytes("warm")).addColumn(F, Q, new byte[1024])).join();
      AsyncBufferedMutator m = conn.getBufferedMutator(tn);
      out("RESULT writeBufferSize=" + m.getWriteBufferSize() + " mutatorClass=" + m.getClass().getName());
      AtomicLong completed = new AtomicLong(), failed = new AtomicLong();
      AtomicLong firstFailNs = new AtomicLong(-1);
      final StringBuilder firstErr = new StringBuilder();
      long b = heapAfterGc();
      out("RESULT heapB=" + b);
      long stopNs = 0;
      if (pause) {
        signal("STOP", rs);
        stopNs = System.nanoTime();
      }
      long s0 = System.nanoTime();
      long accepted = 0;
      for (int i = 0; i < n; i++) {
        m.mutate(put(i, rnd)).whenComplete((r, e) -> {
          if (e == null) {
            completed.incrementAndGet();
          } else {
            if (failed.getAndIncrement() == 0) {
              firstFailNs.set(System.nanoTime());
              synchronized (firstErr) {
                firstErr.append(e.toString().replace(' ', '_'));
              }
            }
          }
        });
        accepted++;
      }
      double submitS = (System.nanoTime() - s0) / 1e9;
      long buf = buffered(m);
      long failedBeforeP = failed.get();
      long completedBeforeP = completed.get();
      long p = heapAfterGc();
      out("RESULT accepted=" + accepted + " submitSeconds=" + submitS + " bufferedSizeAtP=" + buf
        + " completedBeforeP=" + completedBeforeP + " failedBeforeP=" + failedBeforeP + " heapP=" + p
        + " PminusB=" + (p - b) + " PminusB_over_sumH=" + String.format("%.4f", (double) (p - b) / sumH));
      out("MEASURE " + self);
      Thread.sleep(8000);
      if (pause) {
        signal("CONT", rs);
        out("RESULT pauseSeconds=" + String.format("%.3f", (System.nanoTime() - stopNs) / 1e9));
      }
      m.flush();
      long w0 = System.nanoTime();
      while (completed.get() + failed.get() < n
        && System.nanoTime() - w0 < TimeUnit.SECONDS.toNanos(300)) {
        Thread.sleep(200);
      }
      out("RESULT completed=" + completed.get() + " failed=" + failed.get() + " firstErr=" + firstErr
        + " completionWaitSeconds=" + String.format("%.1f", (System.nanoTime() - w0) / 1e9));
      long e = heapAfterGc();
      out("RESULT heapE=" + e + " EminusB=" + (e - b));
      m.close();
      conn.close();
    } else {
      Connection conn = ConnectionFactory.createConnection(conf);
      try (Table t = conn.getTable(tn)) {
        t.put(new Put(Bytes.toBytes("warm")).addColumn(F, Q, new byte[1024]));
      }
      BufferedMutator m = conn.getBufferedMutator(tn);
      out("RESULT writeBufferSize=" + m.getWriteBufferSize() + " mutatorClass=" + m.getClass().getName());
      AtomicLong accepted = new AtomicLong(), failed = new AtomicLong();
      final StringBuilder err = new StringBuilder();
      long b = heapAfterGc();
      out("RESULT heapB=" + b);
      signal("STOP", rs);
      long stopNs = System.nanoTime();
      Thread prod = new Thread(() -> {
        try {
          for (int i = 0; i < n; i++) {
            accepted.incrementAndGet();
            m.mutate(put(i, rnd));
          }
          m.flush();
        } catch (Exception ex) {
          failed.incrementAndGet();
          synchronized (err) {
            err.append(ex.toString().replace(' ', '_'));
          }
        }
      }, "producer");
      prod.setDaemon(true);
      prod.start();
      long until = stopNs + TimeUnit.SECONDS.toNanos(20);
      while (System.nanoTime() < until) {
        Thread.sleep(50);
      }
      long acc = accepted.get();
      long p = heapAfterGc();
      long acc2 = accepted.get();
      out("RESULT acceptedAt20s=" + acc + " acceptedAfterGc=" + acc2 + " floorXh+1=" + (x / h + 1)
        + " heapP=" + p + " PminusB=" + (p - b) + " limitSync=" + (long) (1.5 * x + 16 * 1048576L)
        + " producerState=" + prod.getState());
      out("MEASURE " + self);
      Thread.sleep(8000);
      signal("CONT", rs);
      out("RESULT pauseSeconds=" + String.format("%.3f", (System.nanoTime() - stopNs) / 1e9));
      prod.join(TimeUnit.SECONDS.toMillis(300));
      out("RESULT producerDone=" + !prod.isAlive() + " accepted=" + accepted.get() + " failed="
        + failed.get() + " err=" + err);
      long e = heapAfterGc();
      out("RESULT heapE=" + e + " EminusB=" + (e - b));
      m.close();
      conn.close();
    }
    out("DONE");
    System.exit(0);
  }
}
