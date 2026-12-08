import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.util.GenericOptionsParser;

public class BmCap {
  // args after -D options: table nPuts valueSize threads preHoldSec postHoldSec
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String[] r = new GenericOptionsParser(conf, a).getRemainingArgs();
    TableName tn = TableName.valueOf(r[0]);
    final int n = Integer.parseInt(r[1]);
    int vs = Integer.parseInt(r[2]);
    int threads = Integer.parseInt(r[3]);
    long pre = Long.parseLong(r[4]), post = Long.parseLong(r[5]);
    final byte[] cf = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    final byte[] v = new byte[vs];
    new Random(1).nextBytes(v);
    Field f = Class.forName("org.apache.hadoop.hbase.client.BufferedMutatorImpl")
      .getDeclaredField("currentWriteBufferSize");
    f.setAccessible(true);
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutator bm = c.getBufferedMutator(tn)) {
      final AtomicLong cur = (AtomicLong) f.get(bm);
      long m = new Put(Bytes.toBytes(String.format("r%010d", 0))).addColumn(cf, q, v).heapSize();
      System.out.println("READY impl=" + bm.getClass().getName() + " W=" + bm.getWriteBufferSize()
        + " m=" + m + " pid=" + java.lang.management.ManagementFactory.getRuntimeMXBean().getName());
      Thread.sleep(pre * 1000);
      final AtomicLong next = new AtomicLong(), max = new AtomicLong();
      long t0 = System.currentTimeMillis();
      List<Thread> ts = new ArrayList<>();
      for (int k = 0; k < threads; k++) {
        Thread t = new Thread(() -> {
          try {
            long i;
            while ((i = next.getAndIncrement()) < n) {
              Put p = new Put(Bytes.toBytes(String.format("r%010d", i)));
              p.addColumn(cf, q, v);
              bm.mutate(p);
              max.accumulateAndGet(cur.get(), Math::max);
            }
          } catch (Exception e) {
            e.printStackTrace();
            System.exit(3);
          }
        });
        ts.add(t);
        t.start();
      }
      for (Thread t : ts) t.join();
      System.out.println("WRITTEN n=" + n + " maxBufAfterReturn=" + max.get() + " bufAtRest="
        + cur.get() + " ms=" + (System.currentTimeMillis() - t0));
      Thread.sleep(post * 1000); // window for the at-rest heap histogram
    }
    System.out.println("CLOSED");
  }
}
