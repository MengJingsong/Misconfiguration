/*
 * Cluster-tier client for order 59 (B3a, as amended). Compiled against `hbase classpath` (shaded client).
 * Commands:
 *   create                 table mobcap (one region, DisabledRegionSplitPolicy, compaction off), family f:
 *                          MOB on, threshold 100, block size 256, ROW bloom; table value
 *                          hbase.table.sanity.checks=false (256 B is below the 1 KiB sanity minimum)
 *   load F K               for b in 0..F-1: K puts of 512-byte random values (rows b%04d-r%05d) through a
 *                          BufferedMutator, mutator.flush(), admin.flush(mobcap) -> one MOB file per batch
 *   read F P               P passes of F single-threaded Gets (row b%04d-r00000, setCacheBlocks(false));
 *                          counts values whose length != 512
 *   warm                   discarded warm-up on a separate NON-MOB table o59warm (create if absent, 20 puts,
 *                          20 gets): warms the RPC/Get path without touching the MOB file cache
 * Prints one line per command: "MOBCAP cmd=... ok=... bad=... ms=... epoch=..."
 */
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.regionserver.BloomType;
import org.apache.hadoop.hbase.util.Bytes;

public class MobCapLoad {
  static final TableName T = TableName.valueOf("mobcap");
  static final TableName W = TableName.valueOf("o59warm");
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");

  public static void main(String[] args) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    long t0 = System.currentTimeMillis();
    String cmd = args[0];
    long ok = 0, bad = 0;
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      if (cmd.equals("create")) {
        // block size 256 < the 1 KiB table sanity minimum (TableDescriptorChecker): bypass for this table (A6)
        admin.createTable(TableDescriptorBuilder.newBuilder(T).setCompactionEnabled(false)
          .setValue("hbase.table.sanity.checks", "false")
          .setRegionSplitPolicyClassName(
            "org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")
          .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(F).setMobEnabled(true)
            .setMobThreshold(100).setBlocksize(256).setBloomFilterType(BloomType.ROW).build())
          .build());
        ok = 1;
      } else if (cmd.equals("load")) {
        int nf = Integer.parseInt(args[1]), k = Integer.parseInt(args[2]);
        Random rnd = new Random(59);
        try (BufferedMutator m = c.getBufferedMutator(T)) {
          for (int b = 0; b < nf; b++) {
            for (int r = 0; r < k; r++) {
              byte[] v = new byte[512];
              rnd.nextBytes(v);
              m.mutate(new Put(Bytes.toBytes(String.format("b%04d-r%05d", b, r))).addColumn(F, Q, v));
            }
            m.flush();
            admin.flush(T);
            ok++;
            if (b % 50 == 49) {
              System.out.println("MOBCAP progress batch=" + (b + 1) + " ms="
                + (System.currentTimeMillis() - t0));
            }
          }
        }
      } else if (cmd.equals("read")) {
        int nf = Integer.parseInt(args[1]), p = Integer.parseInt(args[2]);
        try (Table t = c.getTable(T)) {
          for (int pass = 0; pass < p; pass++) {
            for (int b = 0; b < nf; b++) {
              Get g = new Get(Bytes.toBytes(String.format("b%04d-r00000", b)));
              g.setCacheBlocks(false);
              Result res = t.get(g);
              byte[] v = res.getValue(F, Q);
              if (v != null && v.length == 512) {
                ok++;
              } else {
                bad++;
              }
            }
          }
        }
      } else if (cmd.equals("warm")) {
        if (!admin.tableExists(W)) {
          admin.createTable(TableDescriptorBuilder.newBuilder(W)
            .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
        }
        try (Table t = c.getTable(W)) {
          for (int i = 0; i < 20; i++) {
            t.put(new Put(Bytes.toBytes("w" + i)).addColumn(F, Q, new byte[512]));
          }
          for (int i = 0; i < 20; i++) {
            Result res = t.get(new Get(Bytes.toBytes("w" + i)));
            if (res.getValue(F, Q) != null && res.getValue(F, Q).length == 512) {
              ok++;
            } else {
              bad++;
            }
          }
        }
      } else {
        throw new IllegalArgumentException(cmd);
      }
    }
    System.out.println("MOBCAP cmd=" + cmd + " ok=" + ok + " bad=" + bad + " ms="
      + (System.currentTimeMillis() - t0) + " epoch=" + System.currentTimeMillis() / 1000);
  }
}
