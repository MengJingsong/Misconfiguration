// U5 stage 2 data setup (stock client). Creates oc181 (f) with row-000000 (100-byte value) and big-000000
// (1,048,576-byte value) and oc181v (f) with v-0 (100-byte value), all table defaults; flushes; reads back;
// writes the full region name of oc181 (Bytes.toStringBinary) to <out>/region.txt and the RS address to <out>/rs.txt.
import java.io.*;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class Setup {
  public static void main(String[] a) throws Exception {
    String out = a[0];
    Configuration conf = HBaseConfiguration.create();
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
    byte[] small = new byte[100]; Arrays.fill(small, (byte) 's');
    byte[] big = new byte[1048576]; Arrays.fill(big, (byte) 'b');
    try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
      for (String t : new String[] {"oc181", "oc181v"}) {
        TableName tn = TableName.valueOf(t);
        if (!ad.tableExists(tn)) ad.createTable(TableDescriptorBuilder.newBuilder(tn)
          .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
      }
      try (Table t = c.getTable(TableName.valueOf("oc181"))) {
        t.put(new Put(Bytes.toBytes("row-000000")).addColumn(F, Q, small));
        t.put(new Put(Bytes.toBytes("big-000000")).addColumn(F, Q, big));
      }
      try (Table t = c.getTable(TableName.valueOf("oc181v"))) {
        t.put(new Put(Bytes.toBytes("v-0")).addColumn(F, Q, small));
      }
      ad.flush(TableName.valueOf("oc181")); ad.flush(TableName.valueOf("oc181v"));
      Thread.sleep(2000);
      try (Table t = c.getTable(TableName.valueOf("oc181"))) {
        Result r1 = t.get(new Get(Bytes.toBytes("row-000000")));
        Result r2 = t.get(new Get(Bytes.toBytes("big-000000")));
        System.out.println("READBACK row-000000 cells=" + r1.size() + " len=" + r1.getValue(F, Q).length
          + " big-000000 cells=" + r2.size() + " len=" + r2.getValue(F, Q).length);
      }
      try (Table t = c.getTable(TableName.valueOf("oc181v"))) {
        Result r = t.get(new Get(Bytes.toBytes("v-0")));
        System.out.println("READBACK v-0 cells=" + r.size() + " len=" + r.getValue(F, Q).length);
      }
      try (RegionLocator rl = c.getRegionLocator(TableName.valueOf("oc181"))) {
        HRegionLocation loc = rl.getRegionLocation(Bytes.toBytes("row-000000"), true);
        String rn = Bytes.toStringBinary(loc.getRegion().getRegionName());
        System.out.println("REGION " + rn);
        System.out.println("RS " + loc.getServerName().getHostname() + ":" + loc.getServerName().getPort());
        try (PrintWriter w = new PrintWriter(out + "/region.txt")) { w.println(rn); }
        try (PrintWriter w = new PrintWriter(out + "/rs.txt")) {
          w.println(loc.getServerName().getHostname() + " " + loc.getServerName().getPort());
        }
      }
    }
  }
}
