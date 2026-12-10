// Stage-4 cluster client, order 76, hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous
// (B3 as amended A4-A6, 2026-12-09). The as-filed B3a AppendLoop plus one line that prints the table descriptor's
// hbase.server.keyvalue.maxsize value (the knob as set; A5) and epoch marks. Usage: AppendLoop <table> <delta> <max>
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Append;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class AppendLoop {
  public static void main(String[] a) throws Exception {
    String table = a[0];
    int delta = Integer.parseInt(a[1]);
    int max = Integer.parseInt(a[2]);
    byte[] R = Bytes.toBytes("r"), F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 1); // appends are not idempotent
    try (Connection c = ConnectionFactory.createConnection(conf);
      Table t = c.getTable(TableName.valueOf(table)); Admin admin = c.getAdmin()) {
      String desc = admin.getDescriptor(TableName.valueOf(table)).getValue("hbase.server.keyvalue.maxsize");
      System.out.println("DESC table=" + table + " value=" + desc + " clientKvMax="
        + conf.getLong("hbase.client.keyvalue.maxsize", -1) + " epoch=" + System.currentTimeMillis() / 1000);
      int ok = 0;
      String fail = "none";
      for (int i = 1; i <= max; i++) {
        try {
          t.append(new Append(R).addColumn(F, Q, new byte[delta]).setReturnResults(false));
          ok++;
        } catch (java.io.IOException e) {
          fail = e.getClass().getName() + ": " + e.getMessage();
          break;
        }
      }
      Cell cell = t.get(new Get(R).addColumn(F, Q)).getColumnLatestCell(F, Q);
      System.out.println("APPEND table=" + table + " d=" + delta + " max=" + max + " ok=" + ok + " valueLen="
        + (cell == null ? 0 : cell.getValueLength()) + " epoch=" + System.currentTimeMillis() / 1000
        + " fail=" + fail.replace('\n', ' ').replace('\t', ' '));
    }
  }
}
