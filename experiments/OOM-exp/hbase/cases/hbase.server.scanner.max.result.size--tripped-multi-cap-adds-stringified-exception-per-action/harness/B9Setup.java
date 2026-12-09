// B9 data setup with the STOCK 2.6.7 client (design §2.5 "Data"): table b9 (family f, shipped attributes),
// one row r with one cell f:q = 1,048,576 random bytes; table victim (family f) with 100 rows of 1 KB. No flush.
// Prints the encoded region name of b9 as hex (for B9Raw --region-hex) on a line "REGION_HEX <hex>".
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class B9Setup {
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    long t0 = System.currentTimeMillis();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      byte[] f = Bytes.toBytes("f");
      for (String t : new String[] { "b9", "victim" }) {
        TableName tn = TableName.valueOf(t);
        if (!admin.tableExists(tn)) {
          admin.createTable(TableDescriptorBuilder.newBuilder(tn).setColumnFamily(ColumnFamilyDescriptorBuilder.of(f)).build());
        }
      }
      Random rnd = new Random(20261209L);
      byte[] v = new byte[1048576];
      rnd.nextBytes(v);
      try (Table t = c.getTable(TableName.valueOf("b9"))) {
        t.put(new Put(Bytes.toBytes("r")).addColumn(f, Bytes.toBytes("q"), v));
        Result r = t.get(new Get(Bytes.toBytes("r")));
        System.out.println("b9 row r read back: cells=" + r.size() + " valueLen=" + r.getValue(f, Bytes.toBytes("q")).length);
      }
      try (Table t = c.getTable(TableName.valueOf("victim"))) {
        List<Put> ps = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
          byte[] vv = new byte[1024]; rnd.nextBytes(vv);
          ps.add(new Put(Bytes.toBytes(String.format("v%03d", i))).addColumn(f, Bytes.toBytes("q"), vv));
        }
        t.put(ps);
      }
      try (RegionLocator rl = c.getRegionLocator(TableName.valueOf("b9"))) {
        HRegionLocation loc = rl.getRegionLocation(Bytes.toBytes("r"), true);
        byte[] rn = loc.getRegion().getRegionName();
        StringBuilder sb = new StringBuilder();
        for (byte b : rn) sb.append(String.format("%02x", b));
        System.out.println("b9 region " + loc.getRegion().getRegionNameAsString() + " on " + loc.getServerName());
        System.out.println("REGION_HEX " + sb);
      }
    }
    System.out.println("setup done in " + (System.currentTimeMillis() - t0) + " ms");
  }
}
