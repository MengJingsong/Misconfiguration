// Stage-4 cluster-tier client (B3a) for case
// hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.
// load            : 64 Puts, rows r00..r63, column f:q, 1,048,576-byte random value each (table t1).
// read W [secs]   : one AsyncConnection (one RPC channel to the RS); keeps W AsyncTable.get calls
//                   outstanding (Semaphore(W)); prints its PID once and one progress line per second.
//                   With secs > 0 it stops after secs and exits (warm-up arm).
import java.lang.management.ManagementFactory;
import java.util.Random;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.AsyncTable;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class SlowReader {
  static final TableName T = TableName.valueOf("t1");
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");

  static byte[] row(int i) {
    return Bytes.toBytes(String.format("r%02d", i % 64));
  }

  public static void main(String[] args) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 600000);
    conf.setInt("hbase.client.operation.timeout", 600000);
    conf.setInt("hbase.client.retries.number", 1);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    System.out.println("PID " + pid);
    System.out.flush();
    if (args[0].equals("load")) {
      Random rnd = new Random(42);
      try (Connection c = ConnectionFactory.createConnection(conf); Table t = c.getTable(T)) {
        for (int i = 0; i < 64; i++) {
          byte[] v = new byte[1048576];
          rnd.nextBytes(v);
          t.put(new Put(row(i)).addColumn(F, Q, v));
        }
      }
      System.out.println("LOADED 64");
      return;
    }
    final int w = Integer.parseInt(args[1]);
    final long secs = args.length > 2 ? Long.parseLong(args[2]) : 0;
    final Semaphore sem = new Semaphore(w);
    final AtomicLong ok = new AtomicLong(), fail = new AtomicLong(), bytes = new AtomicLong();
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncTable<?> table = conn.getTable(T);
      long t0 = System.currentTimeMillis();
      long next = t0 + 1000;
      long i = 0;
      while (secs <= 0 || System.currentTimeMillis() - t0 < secs * 1000) {
        if (!sem.tryAcquire(10, java.util.concurrent.TimeUnit.MILLISECONDS)) {
          // fall through to the progress print
        } else {
          table.get(new Get(row((int) (i++ % 64)))).whenComplete((r, e) -> {
            if (e != null) {
              if (fail.incrementAndGet() <= 3) {
                System.out.println("FAIL " + System.currentTimeMillis() + " " + e);
              }
            } else {
              ok.incrementAndGet();
              bytes.addAndGet(r.getValue(F, Q) == null ? 0 : r.getValue(F, Q).length);
            }
            sem.release();
          });
        }
        long now = System.currentTimeMillis();
        if (now >= next) {
          System.out.println("PROG " + now + " ok=" + ok.get() + " fail=" + fail.get() + " bytes="
            + bytes.get() + " outstanding=" + (w - sem.availablePermits()));
          System.out.flush();
          next += 1000;
        }
      }
      // warm-up arm: drain the outstanding calls before closing
      sem.tryAcquire(w, 120, java.util.concurrent.TimeUnit.SECONDS);
      System.out.println("DONE ok=" + ok.get() + " fail=" + fail.get());
    }
  }
}
