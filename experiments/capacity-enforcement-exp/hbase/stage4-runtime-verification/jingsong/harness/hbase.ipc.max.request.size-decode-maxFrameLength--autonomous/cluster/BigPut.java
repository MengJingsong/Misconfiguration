/*
 * Stage-4 probe, order 48 (hbase.ipc.max.request.size-decode-maxFrameLength--autonomous), cluster tier W1 (B3a).
 * Not upstream code. As filed: one Put on row r-<nCells> with nCells columns f:q<i>, each a 1 MiB random value;
 * prints OK or the exception class (and its cause chain), and the elapsed time. Lines carry "O48-PUT <epoch ms>".
 * args: table nCells
 */
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class BigPut {
  static void log(String s) {
    System.out.println("O48-PUT " + System.currentTimeMillis() + " " + s);
  }

  public static void main(String[] a) throws Exception {
    String table = a[0];
    int n = Integer.parseInt(a[1]);
    Configuration conf = HBaseConfiguration.create();
    log("conf hbase.rpc.timeout=" + conf.get("hbase.rpc.timeout") + " hbase.client.retries.number="
      + conf.get("hbase.client.retries.number") + " hbase.client.operation.timeout="
      + conf.get("hbase.client.operation.timeout"));
    try (Connection c = ConnectionFactory.createConnection(conf); Table t = c.getTable(TableName.valueOf(table))) {
      Random r = new Random(48);
      Put p = new Put(Bytes.toBytes("r-" + n));
      for (int i = 0; i < n; i++) {
        byte[] v = new byte[1 << 20];
        r.nextBytes(v);
        p.addColumn(Bytes.toBytes("f"), Bytes.toBytes("q" + i), v);
      }
      log("start n=" + n + " heapSize=" + p.heapSize());
      long t0 = System.nanoTime();
      try {
        t.put(p);
        log("RESULT OK n=" + n + " elapsedMs=" + (System.nanoTime() - t0) / 1000000);
      } catch (Exception e) {
        StringBuilder sb = new StringBuilder();
        for (Throwable x = e; x != null; x = x.getCause()) {
          sb.append(" <- ").append(x.getClass().getName());
        }
        log("RESULT FAIL n=" + n + " elapsedMs=" + (System.nanoTime() - t0) / 1000000 + " class="
          + e.getClass().getName() + " chain=" + sb + " msg=" + String.valueOf(e.getMessage()).replace('\n', ' '));
      }
    }
  }
}
