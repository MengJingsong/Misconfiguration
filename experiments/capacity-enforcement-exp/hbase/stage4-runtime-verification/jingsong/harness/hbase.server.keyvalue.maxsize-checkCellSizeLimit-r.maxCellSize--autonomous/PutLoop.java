// Stage-4 cluster client, order 74, hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous
// (B3 as amended A5-A7, 2026-12-10). The as-filed B3c load.rb in Java (bin/hbase runs a class on HBASE_CLASSPATH),
// plus: the table descriptor's hbase.server.keyvalue.maxsize value and region count (the knob as set), and a Get of
// every row of the class after the puts (what was stored). Usage: PutLoop <table> <V> <N> <rowStart> <class>
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.PrivateCellUtil;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class PutLoop {
  public static void main(String[] a) throws Exception {
    String table = a[0];
    int v = Integer.parseInt(a[1]);
    int n = Integer.parseInt(a[2]);
    int start = Integer.parseInt(a[3]);
    String cls = a[4];
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.keyvalue.maxsize", 0); // client pre-check off
    conf.setInt("hbase.client.retries.number", 1);
    TableName tn = TableName.valueOf(table);
    try (Connection c = ConnectionFactory.createConnection(conf); Table t = c.getTable(tn);
      Admin admin = c.getAdmin()) {
      String desc = admin.getDescriptor(tn).getValue("hbase.server.keyvalue.maxsize");
      System.out.println("DESC table=" + table + " class=" + cls + " value=" + desc + " regions="
        + admin.getRegions(tn).size() + " clientKvMax=" + conf.getLong("hbase.client.keyvalue.maxsize", -1)
        + " epoch=" + System.currentTimeMillis() / 1000);
      byte[] val = new byte[v];
      int ok = 0, rej = 0, operand = -1;
      String first = "none";
      for (int i = 0; i < n; i++) {
        byte[] row = Bytes.toBytes(String.format("r%04d", start + i));
        Put p = new Put(row).addColumn(F, Q, val);
        operand = PrivateCellUtil.estimatedSerializedSizeOf(p.getFamilyCellMap().get(F).get(0));
        try {
          t.put(p);
          ok++;
        } catch (java.io.IOException e) {
          rej++;
          if (rej == 1) {
            first = (e.getClass().getName() + ": " + e.getMessage()).replace('\n', ' ').replace('\t', ' ');
            if (first.length() > 600) {
              first = first.substring(0, 600);
            }
          }
        }
      }
      int readable = 0;
      long maxLen = -1, minLen = Long.MAX_VALUE;
      for (int i = 0; i < n; i++) {
        Cell cell = t.get(new Get(Bytes.toBytes(String.format("r%04d", start + i))).addColumn(F, Q))
          .getColumnLatestCell(F, Q);
        if (cell != null) {
          readable++;
          maxLen = Math.max(maxLen, cell.getValueLength());
          minLen = Math.min(minLen, cell.getValueLength());
        }
      }
      System.out.println("CLASS table=" + table + " class=" + cls + " V=" + v + " N=" + n + " operand=" + operand
        + " accepted=" + ok + " rejected=" + rej + " readable=" + readable + " maxLen=" + maxLen + " minLen="
        + (readable == 0 ? -1 : minLen) + " epoch=" + System.currentTimeMillis() / 1000 + " first=" + first);
    }
  }
}
