// OOM-exp hbase:S8 stage-2 harness (design §2.5): the tenant's light writer, stock client, default client settings.
// Usage (user tenant via HADOOP_USER_NAME):
//   S8Write <spread|concentrated> <n_regions> <batch> <families> [stepdir]
// Each Put has one cell per family (a, b, c[, d, e, f]), qualifier q, 16-byte value.
//   spread:       row r%05d-00000 for region i = 0..n-1 (one row per pre-split region -> F new stores per Put)
//   concentrated: row r00000-%05d for i = 0..n-1 (all in region 0; same row length, cells, sizes and batches)
// Table.put(List<Put>) per batch; logs "ACK batch=<j> puts=<acked> stores=<F*acked Puts> t=<ms>" or the exception.
// Step mode (CAL): after batch j it writes <stepdir>/acked-<j> and waits for <stepdir>/go-<j>.
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValueUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class S8Write {
  static void log(String s) {
    System.out.println(System.currentTimeMillis() + " " + s);
    System.out.flush();
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    int n = Integer.parseInt(a[1]);
    int batch = Integer.parseInt(a[2]);
    int F = Integer.parseInt(a[3]);
    File stepdir = a.length > 4 ? new File(a[4]) : null;
    byte[] q = Bytes.toBytes("q");
    byte[] val = Bytes.toBytes("0123456789abcdef");
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf);
      Table t = c.getTable(TableName.valueOf("trickle"))) {
      long acked = 0;
      int j = 0;
      boolean printed = false;
      for (int start = 0; start < n; start += batch) {
        j++;
        List<Put> ps = new ArrayList<>();
        for (int i = start; i < Math.min(n, start + batch); i++) {
          String row = mode.equals("spread") ? String.format("r%05d-00000", i) : String.format("r00000-%05d", i);
          Put p = new Put(Bytes.toBytes(row));
          for (int f = 0; f < F; f++) {
            p.addColumn(Bytes.toBytes(String.valueOf((char) ('a' + f))), q, val);
          }
          if (!printed) {
            log("CELL serialized length (KeyValue.getSerializedSize) = "
              + KeyValueUtil.copyToNewKeyValue(p.getFamilyCellMap().values().iterator().next().get(0)).getSerializedSize() + " B; row=" + row);
            printed = true;
          }
          ps.add(p);
        }
        long t0 = System.currentTimeMillis();
        try {
          t.put(ps);
        } catch (Exception e) {
          log("ERR batch=" + j + " afterMs=" + (System.currentTimeMillis() - t0) + " " + e.toString().replace('\n', ' '));
          System.exit(5);
        }
        acked += ps.size();
        log("ACK batch=" + j + " puts=" + acked + " stores=" + (mode.equals("spread") ? F * acked : F)
          + " cells=" + F * acked + " ms=" + (System.currentTimeMillis() - t0));
        if (stepdir != null) {
          new File(stepdir, "acked-" + j).createNewFile();
          File go = new File(stepdir, "go-" + j);
          while (!go.exists()) Thread.sleep(200);
        }
      }
      log("WRITE_DONE mode=" + mode + " n=" + n + " puts=" + acked);
    }
    System.exit(0);
  }
}
