import java.io.File;
import java.lang.management.ManagementFactory;
import java.util.concurrent.ThreadLocalRandom;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class MuxLoad {
  // args: N M V goFile flushMs(0 = default 100)
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]), m = Integer.parseInt(a[1]), v = Integer.parseInt(a[2]);
    String go = a[3]; long flushMs = Long.parseLong(a[4]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 300000);
    conf.setInt("hbase.rpc.write.timeout", 300000);
    if (flushMs > 0) conf.setLong("hbase.tablemultiplexer.flush.period.ms", flushMs);
    TableName t = TableName.valueOf("mtx");
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    try (Connection conn = ConnectionFactory.createConnection(conf);
         RegionLocator rl = conn.getRegionLocator(t)) {
      rl.getRegionLocation(Bytes.toBytes("r")); // warm the location cache (one-region table)
      HTableMultiplexer mux = new HTableMultiplexer(conn, conf, n);
      System.out.println("READY pid=" + ManagementFactory.getRuntimeMXBean().getName());
      while (!new File(go).exists()) Thread.sleep(200);
      long acc = 0, rej = 0, t0 = System.nanoTime();
      for (int i = 0; i < m; i++) {
        byte[] val = new byte[v];
        ThreadLocalRandom.current().nextBytes(val);
        Put p = new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(f, q, val);
        if (mux.put(t, p)) acc++; else rej++;
      }
      System.out.printf("LOADED n=%d m=%d accepted=%d rejected=%d ms=%d s0=%d%n", n, m, acc, rej,
        (System.nanoTime() - t0) / 1000000, new Put(Bytes.toBytes("r000000000"))
          .addColumn(f, q, new byte[v]).heapSize());
      Thread.sleep(5000);
      HTableMultiplexer.HTableMultiplexerStatus s = mux.getHTableMultiplexerStatus();
      System.out.printf("STATUS buffered=%d failed=%d servers=%d%n", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter(), s.getBufferedCounterForEachRegionServer().size());
      System.out.println("MEASURE NOW");
      while (!new File(go + ".done").exists()) Thread.sleep(200);
      Thread.sleep(3000);
      s = mux.getHTableMultiplexerStatus();
      System.out.printf("FINAL buffered=%d failed=%d%n", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter());
    }
    System.exit(0);
  }
}
