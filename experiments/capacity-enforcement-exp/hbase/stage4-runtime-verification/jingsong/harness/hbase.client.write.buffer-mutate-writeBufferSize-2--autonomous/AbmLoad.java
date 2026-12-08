import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncBufferedMutator;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;

/** args: table wbBytes|- totalHeapBytes valueLen putsPerCall rateHeapBytesPerSec(0=unpaced)
 *        flushEveryHeapBytes(0=never) */
public class AbmLoad {
  public static void main(String[] a) throws Exception {
    String table = a[0];
    long total = Long.parseLong(a[2]);
    int valueLen = Integer.parseInt(a[3]);
    int perCall = Integer.parseInt(a[4]);
    long rate = Long.parseLong(a[5]);
    long flushEvery = Long.parseLong(a[6]);
    Configuration conf = HBaseConfiguration.create();
    if (!a[1].equals("-")) conf.setLong("hbase.client.write.buffer", Long.parseLong(a[1]));
    conf.setLong("hbase.client.write.buffer.periodicflush.timeout.ms", 0);
    conf.setInt("hbase.client.write.buffer.maxmutations", -1);
    byte[] cf = Bytes.toBytes("f"), cq = Bytes.toBytes("q"), val = new byte[valueLen];
    new Random(1).nextBytes(val);
    Put probe = mk(0, cf, cq, val);
    long h = probe.heapSize();
    int ser = probe.getFamilyCellMap().get(cf).get(0).getSerializedSize();
    AtomicLong outstanding = new AtomicLong(), ok = new AtomicLong(), failed = new AtomicLong();
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncBufferedMutator m = conn.getBufferedMutator(TableName.valueOf(table));
      System.out.printf("CONFIG wb=%d heapPerPut=%d serializedCell=%d putsPerCall=%d "
        + "callHeap=%d total=%d rate=%d flushEvery=%d%n", m.getWriteBufferSize(), h, ser,
        perCall, h * perCall, total, rate, flushEvery);
      long start = System.nanoTime(), sent = 0, sinceFlush = 0, row = 0;
      // A6: print-only STAT line every second (elapsed ms, puts issued, outstanding futures)
      final AtomicLong issued = new AtomicLong();
      final long t0 = start;
      java.util.concurrent.ScheduledExecutorService stat =
        java.util.concurrent.Executors.newSingleThreadScheduledExecutor(r -> {
          Thread t = new Thread(r, "abm-stat");
          t.setDaemon(true);
          return t;
        });
      stat.scheduleAtFixedRate(() -> System.out.printf("STAT ms=%d issued=%d outstanding=%d%n",
        (System.nanoTime() - t0) / 1_000_000L, issued.get(), outstanding.get()), 1, 1,
        java.util.concurrent.TimeUnit.SECONDS);
      while (sent < total) {
        List<Put> call = new ArrayList<>(perCall);
        for (int i = 0; i < perCall; i++) { call.add(mk(row++, cf, cq, val)); }
        outstanding.addAndGet(perCall);
        issued.addAndGet(perCall);
        for (CompletableFuture<Void> f : m.mutate(call)) {
          f.whenComplete((r, e) -> {
            outstanding.decrementAndGet();
            if (e != null) { failed.incrementAndGet(); } else { ok.incrementAndGet(); }
          });
        }
        sent += h * perCall;
        sinceFlush += h * perCall;
        if (flushEvery > 0 && sinceFlush >= flushEvery) { m.flush(); sinceFlush = 0; }
        if (rate > 0) {
          long dueNs = (long) (sent * 1e9 / rate), nowNs = System.nanoTime() - start;
          if (dueNs > nowNs) { Thread.sleep((dueNs - nowNs) / 1_000_000L); }
        }
      }
      m.flush();
      while (outstanding.get() > 0) { Thread.sleep(100); }
      m.close();
      stat.shutdownNow();
      System.out.printf("DONE puts=%d ok=%d failed=%d elapsedMs=%d%n", row, ok.get(),
        failed.get(), (System.nanoTime() - start) / 1_000_000L);
    }
  }

  static Put mk(long i, byte[] cf, byte[] cq, byte[] v) {
    return new Put(Bytes.toBytes(String.format("row-%012d", i))).addColumn(cf, cq, v);
  }
}
