// Stage-4 harness, case perRegionServerBufferQueueSize-put-capacity--autonomous, cluster tier B3
// (the filed B3a MuxLoad as amended A7-A8, 2026-12-08). Not upstream.
//  A7  after the location-cache warm-up, one plain Table.put + get of row "warm" warms the RPC
//      connection to the RegionServer (the multiplexer is not used, so no worker exists yet);
//  A8  STATUS and FINAL also print, per worker, queue.size(), currentProcessingCount,
//      processingList.size() and retryInQueue, read by reflection (the queue / in-flight split
//      that B3d listed as not observable). Lines carry a wall-clock stamp.
import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.List;
import java.util.Map;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class MuxLoad {
  static void p(String s) {
    System.out.println("[" + new java.text.SimpleDateFormat("HH:mm:ss.SSS").format(new java.util.Date()) + "] " + s);
    System.out.flush();
  }

  static String workers(HTableMultiplexer mux) throws Exception {
    Field mf = HTableMultiplexer.class.getDeclaredField("serverToFlushWorkerMap");
    mf.setAccessible(true);
    Map<?, ?> m = (Map<?, ?>) mf.get(mux);
    Class<?> wc = Class.forName("org.apache.hadoop.hbase.client.HTableMultiplexer$FlushWorker");
    Field qf = wc.getDeclaredField("queue"); qf.setAccessible(true);
    Field cf = wc.getDeclaredField("currentProcessingCount"); cf.setAccessible(true);
    Field lf = wc.getDeclaredField("processingList"); lf.setAccessible(true);
    Field rf = wc.getDeclaredField("retryInQueue"); rf.setAccessible(true);
    StringBuilder sb = new StringBuilder("workers=" + m.size());
    for (Map.Entry<?, ?> e : m.entrySet()) {
      Object w = e.getValue();
      sb.append(String.format(" [%s queued=%d inflight=%d processingList=%d retryInQueue=%d]",
        e.getKey(), ((LinkedBlockingQueue<?>) qf.get(w)).size(), ((AtomicInteger) cf.get(w)).get(),
        ((List<?>) lf.get(w)).size(), ((AtomicInteger) rf.get(w)).get()));
    }
    return sb.toString();
  }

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
      p("LOCATION " + rl.getRegionLocation(Bytes.toBytes("r"))); // warm the location cache (one-region table)
      try (Table tb = conn.getTable(t)) { // A7: warm the RPC connection (not through the multiplexer)
        tb.put(new Put(Bytes.toBytes("warm")).addColumn(f, q, Bytes.toBytes("w")));
        p("WARM get=" + Bytes.toString(tb.get(new Get(Bytes.toBytes("warm"))).getValue(f, q)));
      }
      HTableMultiplexer mux = new HTableMultiplexer(conn, conf, n);
      p("READY pid=" + ManagementFactory.getRuntimeMXBean().getName() + " flushMs=" + flushMs
        + " maxHeap=" + Runtime.getRuntime().maxMemory());
      while (!new File(go).exists()) Thread.sleep(200);
      p("GO seen");
      long acc = 0, rej = 0, t0 = System.nanoTime();
      for (int i = 0; i < m; i++) {
        byte[] val = new byte[v];
        ThreadLocalRandom.current().nextBytes(val);
        Put pt = new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(f, q, val);
        if (mux.put(t, pt)) acc++; else rej++;
      }
      p(String.format("LOADED n=%d m=%d accepted=%d rejected=%d ms=%d s0=%d", n, m, acc, rej,
        (System.nanoTime() - t0) / 1000000, new Put(Bytes.toBytes("r000000000"))
          .addColumn(f, q, new byte[v]).heapSize()));
      Thread.sleep(5000);
      HTableMultiplexer.HTableMultiplexerStatus s = mux.getHTableMultiplexerStatus();
      p(String.format("STATUS buffered=%d failed=%d servers=%d %s", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter(), s.getBufferedCounterForEachRegionServer().size(), workers(mux)));
      p("MEASURE NOW");
      while (!new File(go + ".done").exists()) Thread.sleep(200);
      Thread.sleep(3000);
      s = mux.getHTableMultiplexerStatus();
      p(String.format("FINAL buffered=%d failed=%d %s", s.getTotalBufferedCounter(),
        s.getTotalFailedCounter(), workers(mux)));
    }
    System.exit(0);
  }
}
