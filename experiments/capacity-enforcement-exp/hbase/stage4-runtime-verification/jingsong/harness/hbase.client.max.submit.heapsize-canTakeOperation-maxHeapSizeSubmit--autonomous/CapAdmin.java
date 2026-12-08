// Stage-4 harness o11 (A5, 2026-12-08): table set-up for B3 through the Admin API.
// modes: create1 (drop + create one region) | create2 (drop + create split at PE format(10000), balancer off, place
// '' -> RS port 16020 and the second region -> 16021) | regions (print only). Family info0, DisabledRegionSplitPolicy.
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class CapAdmin {
  static final TableName T = TableName.valueOf("SubmitCap");
  static final String POLICY = "org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy";
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
      String mode = a[0];
      if (mode.startsWith("create")) {
        if (ad.tableExists(T)) { if (ad.isTableEnabled(T)) ad.disableTable(T); ad.deleteTable(T); }
        TableDescriptor td = TableDescriptorBuilder.newBuilder(T)
          .setColumnFamily(ColumnFamilyDescriptorBuilder.of("info0")).setRegionSplitPolicyClassName(POLICY).build();
        if (mode.equals("create2")) {
          System.out.println("balancer was on: " + ad.balancerSwitch(false, true));
          ad.createTable(td, new byte[][] { Bytes.toBytes(String.format("%026d", 10000)) });
          place(c, ad);
        } else {
          ad.createTable(td);
        }
      }
      print(c, ad);
    }
  }
  static void place(Connection c, Admin ad) throws Exception {
    ServerName rs0 = null, rs1 = null;
    for (ServerName sn : ad.getRegionServers()) { if (sn.getPort() == 16020) rs0 = sn; if (sn.getPort() == 16021) rs1 = sn; }
    if (rs0 == null || rs1 == null) throw new IllegalStateException("need RS on 16020 and 16021: " + ad.getRegionServers());
    for (int tries = 0; tries < 60; tries++) {
      boolean ok = true;
      try (RegionLocator rl = c.getRegionLocator(T)) {
        rl.clearRegionLocationCache();
        for (HRegionLocation l : rl.getAllRegionLocations()) {
          ServerName want = l.getRegion().getStartKey().length == 0 ? rs0 : rs1;
          if (!want.equals(l.getServerName())) {
            ok = false;
            System.out.println("move " + l.getRegion().getEncodedName() + " " + l.getServerName() + " -> " + want);
            ad.move(l.getRegion().getEncodedNameAsBytes(), want);
          }
        }
      }
      if (ok) return;
      Thread.sleep(2000);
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
