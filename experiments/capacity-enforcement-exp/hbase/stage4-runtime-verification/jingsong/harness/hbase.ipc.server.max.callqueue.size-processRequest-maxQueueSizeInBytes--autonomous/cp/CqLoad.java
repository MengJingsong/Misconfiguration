// Stage-4 o55 cluster-tier load client: B3a listing as filed, with A5 changes (pre-freeze):
//  - outcome classification walks the whole cause chain (class names + messages), not only e and e.getCause();
//  - an optional 5th argument is the row prefix (warm-up rows use another prefix);
//  - PROGRESS / CQLOAD lines carry the epoch in ms; the first message of each outcome class is printed once (FIRST ...).
import java.util.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration; import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*; import org.apache.hadoop.hbase.util.Bytes;
public class CqLoad {
  static final ConcurrentHashMap<String, Boolean> FIRST = new ConcurrentHashMap<>();
  static String chain(Throwable e) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; e != null && i < 20; e = e.getCause(), i++) sb.append(e.getClass().getName()).append(": ").append(e.getMessage()).append(" | ");
    return sb.toString().replace('\n', ' ');
  }
  static void first(String k, String m) { if (FIRST.putIfAbsent(k, true) == null) System.out.println("FIRST " + k + " " + m); }
  public static void main(String[] a) throws Exception {
    TableName tn = TableName.valueOf(a[0]); int C = Integer.parseInt(a[1]), T = Integer.parseInt(a[2]);
    byte[] v = new byte[Integer.parseInt(a[3])]; new Random(1).nextBytes(v);
    final String prefix = a.length > 4 ? a[4] : "r";
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 0);
    conf.setInt("hbase.rpc.timeout", 600000); conf.setInt("hbase.rpc.write.timeout", 600000);
    conf.setInt("hbase.client.operation.timeout", 900000);
    List<Connection> cs = new ArrayList<>();
    for (int c = 0; c < C; c++) { Connection k = ConnectionFactory.createConnection(conf); cs.add(k);
      k.getRegionLocator(tn).getRegionLocation(Bytes.toBytes("r"), true); }
    AtomicInteger ok = new AtomicInteger(), byteCap = new AtomicInteger(), countCap = new AtomicInteger(), other = new AtomicInteger();
    CountDownLatch go = new CountDownLatch(1); ExecutorService ex = Executors.newFixedThreadPool(C * T);
    List<Future<?>> fs = new ArrayList<>();
    for (int c = 0; c < C; c++) for (int t = 0; t < T; t++) { final Connection k = cs.get(c); final String row = prefix + "-" + c + "-" + t;
      fs.add(ex.submit(() -> { try (Table tb = k.getTable(tn)) { go.await();
          tb.put(new Put(Bytes.toBytes(row)).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), v)); ok.incrementAndGet();
        } catch (Throwable e) { String m = chain(e);
          if (m.contains("max.callqueue.size too small")) { byteCap.incrementAndGet(); first("byteCap", m); }
          else if (m.contains("too many items queued")) { countCap.incrementAndGet(); first("countCap", m); }
          else { other.incrementAndGet(); first("other", m); e.printStackTrace(); } } return null; })); }
    System.out.printf("%d GO C=%d T=%d value=%d prefix=%s%n", System.currentTimeMillis(), C, T, v.length, prefix);
    go.countDown();
    Thread p = new Thread(() -> { try { while (true) { Thread.sleep(1000); System.out.printf("%d PROGRESS ok=%d byteCap=%d countCap=%d other=%d%n",
        System.currentTimeMillis(), ok.get(), byteCap.get(), countCap.get(), other.get()); } } catch (InterruptedException e) {} });
    p.setDaemon(true); p.start();
    for (Future<?> f : fs) f.get();
    System.out.printf("%d CQLOAD C=%d T=%d value=%d ok=%d byteCap=%d countCap=%d other=%d%n", System.currentTimeMillis(), C, T, v.length, ok.get(), byteCap.get(), countCap.get(), other.get());
    ex.shutdown(); for (Connection k : cs) k.close();
    System.exit(0);
  }
}
