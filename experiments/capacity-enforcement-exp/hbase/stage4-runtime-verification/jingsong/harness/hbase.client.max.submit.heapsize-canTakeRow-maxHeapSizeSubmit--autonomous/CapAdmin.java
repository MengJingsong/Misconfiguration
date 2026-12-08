// Stage-4 harness o10 (A5, 2026-12-08): table set-up for B3 through the Admin API instead of hbase-shell parsing.
// modes: create1 | truncate1 | create2 | truncate2 | regions
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class CapAdmin {
  static final TableName T = TableName.valueOf("capprobe");
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
      String mode = a[0];
      if (mode.startsWith("create")) {
        if (ad.tableExists(T)) { if (ad.isTableEnabled(T)) ad.disableTable(T); ad.deleteTable(T); }
        TableDescriptor td = TableDescriptorBuilder.newBuilder(T)
          .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f"))
          .setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy").build();
        if (mode.equals("create2")) {
          System.out.println("balancer was on: " + ad.balancerSwitch(false, true));
          ad.createTable(td, new byte[][] { Bytes.toBytes("b") });
        } else {
          ad.createTable(td);
        }
      } else if (mode.startsWith("truncate")) {
        ad.disableTable(T);
        ad.truncateTable(T, true);
      }
      if (mode.endsWith("2")) place(c, ad);
      print(c, ad);
    }
  }
  static void place(Connection c, Admin ad) throws Exception {
    ServerName rs0 = null, rs1 = null;
    for (ServerName sn : ad.getRegionServers()) { if (sn.getPort() == 16020) rs0 = sn; if (sn.getPort() == 16021) rs1 = sn; }
    if (rs0 == null || rs1 == null) throw new IllegalStateException("need RS on 16020 and 16021: " + ad.getRegionServers());
    for (int tries = 0; tries < 60; tries++) {
      boolean ok = true;
      for (HRegionLocation l : c.getRegionLocator(T).getAllRegionLocations()) {
        ServerName want = l.getRegion().getStartKey().length == 0 ? rs0 : rs1;
        if (!want.equals(l.getServerName())) {
          ok = false;
          System.out.println("move " + l.getRegion().getEncodedName() + " " + l.getServerName() + " -> " + want);
          ad.move(l.getRegion().getEncodedNameAsBytes(), want);
        }
      }
      if (ok) return;
      Thread.sleep(2000);
      c.getRegionLocator(T).clearRegionLocationCache();
    }
    throw new IllegalStateException("placement failed");
  }
  static void print(Connection c, Admin ad) throws Exception {
    try (RegionLocator rl = c.getRegionLocator(T)) {
      rl.clearRegionLocationCache();
      for (HRegionLocation l : rl.getAllRegionLocations())
        System.out.println("REGION start='" + Bytes.toStringBinary(l.getRegion().getStartKey()) + "' "
          + l.getRegion().getEncodedName() + " on " + l.getServerName());
    }
    System.out.println("SPLITPOLICY " + ad.getDescriptor(T).getRegionSplitPolicyClassName());
    System.out.println("SERVERS " + ad.getRegionServers());
  }
}
