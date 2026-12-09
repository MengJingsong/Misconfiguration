// Stage-4 client for order 58 (hbase.mob.file.cache.size), cluster tier B3. Not upstream code.
// javac -cp "$(hbase classpath)" MobCacheLoad.java ; java -cp "$(hbase classpath):." MobCacheLoad <mode> [args]
// Modes: create | load <rounds> | loadw | check | warm | read <n> | readpar <n> <threads>
// Every output line starts with "O58C-" and carries the client epoch (ms).
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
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
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.regionserver.BloomType;
import org.apache.hadoop.hbase.util.Bytes;

public class MobCacheLoad {
  static final byte[] FAM = Bytes.toBytes("f");
  static final byte[] QUAL = Bytes.toBytes("q");
  static final TableName T = TableName.valueOf("mobt");
  static final TableName W = TableName.valueOf("mobw");
  static final int REGIONS = 20, K = 1000, VLEN = 1100, WFILES = 3, WROWS = 10;

  static void out(String s) {
    System.out.println("O58C-" + s + " epochMs=" + System.currentTimeMillis());
    System.out.flush();
  }

  static TableDescriptor td(TableName tn) {
    return TableDescriptorBuilder.newBuilder(tn).setCompactionEnabled(false)
      .setRegionSplitPolicyClassName(
        "org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(FAM).setMobEnabled(true)
        .setMobThreshold(1000).setBlocksize(1024).setBloomFilterType(BloomType.ROW).build())
      .build();
  }

  static String row(int j, int r, int k) {
    return String.format("%02d-%03d-%04d", j, r, k);
  }

  static boolean ok(Result res) {
    Cell c = res.getColumnLatestCell(FAM, QUAL);
    return c != null && c.getValueLength() == VLEN;
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String mode = a[0];
    try (Connection conn = ConnectionFactory.createConnection(conf); Admin admin = conn.getAdmin()) {
      switch (mode) {
        case "create": {
          byte[][] splits = new byte[REGIONS - 1][];
          for (int j = 1; j < REGIONS; j++) {
            splits[j - 1] = Bytes.toBytes(String.format("%02d", j));
          }
          admin.createTable(td(T), splits);
          admin.createTable(td(W));
          out("CREATE regions=" + admin.getRegions(T).size() + " w=" + admin.getRegions(W).size());
          break;
        }
        case "load": {
          int rounds = Integer.parseInt(a[1]);
          Random rnd = new Random(5858);
          byte[] v = new byte[VLEN];
          try (BufferedMutator bm = conn.getBufferedMutator(T)) {
            for (int r = 0; r < rounds; r++) {
              for (int j = 0; j < REGIONS; j++) {
                for (int k = 0; k < K; k++) {
                  rnd.nextBytes(v);
                  bm.mutate(new Put(Bytes.toBytes(row(j, r, k))).addColumn(FAM, QUAL, v.clone()));
                }
              }
              bm.flush();
              admin.flush(T);
              out("LOAD round=" + r);
            }
          }
          break;
        }
        case "loadw": {
          Random rnd = new Random(77);
          try (Table t = conn.getTable(W)) {
            for (int r = 0; r < WFILES; r++) {
              List<Put> ps = new ArrayList<>();
              for (int k = 0; k < WROWS; k++) {
                byte[] v = new byte[VLEN];
                rnd.nextBytes(v);
                ps.add(new Put(Bytes.toBytes(String.format("w-%03d-%04d", r, k))).addColumn(FAM,
                  QUAL, v));
              }
              t.put(ps);
              admin.flush(W);
            }
          }
          out("LOADW files=" + WFILES);
          break;
        }
        case "check": {
          boolean t = admin.isTableAvailable(T), w = admin.isTableAvailable(W);
          out("CHECK mobt=" + t + " regions=" + admin.getRegions(T).size() + " mobw=" + w);
          if (!t || !w) {
            System.exit(3);
          }
          break;
        }
        case "warm": {
          int bad = 0;
          try (Table t = conn.getTable(W)) {
            for (int r = 0; r < WFILES; r++) {
              if (!ok(t.get(new Get(Bytes.toBytes(String.format("w-%03d-%04d", r, 0)))))) {
                bad++;
              }
            }
          }
          out("WARM gets=" + WFILES + " bad=" + bad);
          break;
        }
        case "read": {
          int n = Integer.parseInt(a[1]);
          int bad = 0, gets = 0;
          long t0 = System.currentTimeMillis();
          out("READ-START n=" + n);
          try (Table t = conn.getTable(T)) {
            outer: for (int r = 0; ; r++) {
              for (int j = 0; j < REGIONS; j++) {
                if (gets >= n) {
                  break outer;
                }
                if (!ok(t.get(new Get(Bytes.toBytes(row(j, r, 0)))))) {
                  bad++;
                }
                gets++;
              }
            }
          }
          out("READ-END gets=" + gets + " bad=" + bad + " ms=" + (System.currentTimeMillis() - t0));
          break;
        }
        case "readpar": {
          final int n = Integer.parseInt(a[1]);
          final int th = Integer.parseInt(a[2]);
          final AtomicInteger bad = new AtomicInteger(), gets = new AtomicInteger(),
            err = new AtomicInteger();
          final CountDownLatch go = new CountDownLatch(1);
          List<Thread> ts = new ArrayList<>();
          final Table t = conn.getTable(T);
          for (int i = 0; i < th; i++) {
            final int ii = i;
            Thread x = new Thread(() -> {
              try {
                go.await();
                // disjoint slices: global index g = ii, ii+th, ... ; g -> (r = g / 20, j = g % 20)
                for (int g = ii; g < n; g += th) {
                  if (!ok(t.get(new Get(Bytes.toBytes(row(g % REGIONS, g / REGIONS, 0)))))) {
                    bad.incrementAndGet();
                  }
                  gets.incrementAndGet();
                }
              } catch (Throwable e) {
                err.incrementAndGet();
                e.printStackTrace();
              }
            });
            ts.add(x);
            x.start();
          }
          long t0 = System.currentTimeMillis();
          out("READPAR-START n=" + n + " threads=" + th);
          go.countDown();
          for (Thread x : ts) {
            x.join();
          }
          t.close();
          out("READPAR-END gets=" + gets.get() + " bad=" + bad.get() + " errors=" + err.get()
            + " ms=" + (System.currentTimeMillis() - t0));
          break;
        }
        default:
          throw new IllegalArgumentException(mode);
      }
    }
  }
}
