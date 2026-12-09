// C7 data load with the STOCK 2.6.7 client (design §2.5 "C7Load"), run once per case with the RegionServer at the shipped
// default heap. Creates table c7 (one family f, shipped attributes) pre-split at full-01 .. full-29, over-00, qtr-00,
// qtr-01 (33 regions) and writes full-00 .. full-29 (107 cells), qtr-00, qtr-01 (26 cells), over-00 (108 cells): one Put
// of one cell f:qNNN (value 10,000,000 bytes from a PRNG seeded per row) per call, W writer threads (rows taken from a
// queue). Creates table victim (family f) with 100 rows of 1 KB. Then flushes both tables, major-compacts c7, and waits
// until getCompactionState(c7) = NONE and every c7 region has exactly one store file (3 consecutive polls).
// Usage: C7Load [writers=8]
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class C7Load {
  static final byte[] F = Bytes.toBytes("f");
  static final int V = 10_000_000;

  static long seedOf(String row) { return 20261209L * 1000 + row.hashCode(); }

  public static void main(String[] a) throws Exception {
    int writers = a.length > 0 ? Integer.parseInt(a[0]) : 8;
    Configuration conf = HBaseConfiguration.create();
    long t0 = System.currentTimeMillis();
    TableName c7 = TableName.valueOf("c7"), victim = TableName.valueOf("victim");
    List<String> splits = new ArrayList<>();
    for (int i = 1; i < 30; i++) splits.add(String.format("full-%02d", i));
    splits.add("over-00"); splits.add("qtr-00"); splits.add("qtr-01");
    byte[][] sk = new byte[splits.size()][];
    for (int i = 0; i < sk.length; i++) sk[i] = Bytes.toBytes(splits.get(i));
    LinkedHashMap<String, Integer> rows = new LinkedHashMap<>();
    rows.put("over-00", 108);
    for (int i = 0; i < 30; i++) rows.put(String.format("full-%02d", i), 107);
    rows.put("qtr-00", 26); rows.put("qtr-01", 26);
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      if (!admin.tableExists(c7)) {
        TableDescriptor td = TableDescriptorBuilder.newBuilder(c7).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build();
        admin.createTable(td, sk);
      }
      if (!admin.tableExists(victim)) {
        admin.createTable(TableDescriptorBuilder.newBuilder(victim).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
      }
      System.out.println("c7 descriptor: " + admin.getDescriptor(c7));
      System.out.println("c7 regions: " + admin.getRegions(c7).size());
      try (Table t = c.getTable(victim)) {
        Random rnd = new Random(20261209L);
        List<Put> ps = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
          byte[] vv = new byte[1024]; rnd.nextBytes(vv);
          ps.add(new Put(Bytes.toBytes(String.format("v%03d", i))).addColumn(F, Bytes.toBytes("q"), vv));
        }
        t.put(ps);
      }
      ConcurrentLinkedQueue<String> q = new ConcurrentLinkedQueue<>(rows.keySet());
      AtomicLong cells = new AtomicLong(), bytes = new AtomicLong();
      AtomicReference<Throwable> err = new AtomicReference<>();
      ExecutorService ex = Executors.newFixedThreadPool(writers);
      for (int w = 0; w < writers; w++) {
        ex.submit(() -> {
          try (Table t = c.getTable(c7)) {
            String row;
            byte[] v = new byte[V];
            while ((row = q.poll()) != null && err.get() == null) {
              Random rnd = new Random(seedOf(row));
              long rt = System.currentTimeMillis();
              for (int i = 0; i < rows.get(row); i++) {
                rnd.nextBytes(v);
                t.put(new Put(Bytes.toBytes(row)).addColumn(F, Bytes.toBytes(String.format("q%03d", i)), v));
                cells.incrementAndGet(); bytes.addAndGet(V);
              }
              System.out.println(System.currentTimeMillis() + " row " + row + " " + rows.get(row) + " cells in "
                + (System.currentTimeMillis() - rt) + " ms; total cells " + cells.get());
            }
          } catch (Throwable e) { err.compareAndSet(null, e); e.printStackTrace(); }
          return null;
        });
      }
      ex.shutdown();
      ex.awaitTermination(1, TimeUnit.DAYS);
      if (err.get() != null) { System.out.println("LOAD FAILED " + err.get()); System.exit(2); }
      long tl = System.currentTimeMillis();
      System.out.println("puts done: cells " + cells.get() + " value bytes " + bytes.get() + " in " + (tl - t0) + " ms");
      admin.flush(c7); admin.flush(victim);
      System.out.println(System.currentTimeMillis() + " flush requested");
      Thread.sleep(30_000);
      admin.majorCompact(c7);
      System.out.println(System.currentTimeMillis() + " major compaction requested");
      int ok = 0;
      while (ok < 3) {
        Thread.sleep(20_000);
        CompactionState cs = admin.getCompactionState(c7);
        int one = 0, total = 0; long sfMB = 0;
        for (ServerName sn : admin.getRegionServers()) {
          for (RegionMetrics rm : admin.getRegionMetrics(sn, c7)) {
            total++; if (rm.getStoreFileCount() == 1) one++;
            sfMB += (long) rm.getStoreFileSize().get(Size.Unit.MEGABYTE);
          }
        }
        System.out.println(System.currentTimeMillis() + " compactionState " + cs + " regions " + total + " with 1 store file "
          + one + " storefile MB " + sfMB);
        ok = (cs == CompactionState.NONE && one == total && total == 33) ? ok + 1 : 0;
      }
      for (ServerName sn : admin.getRegionServers()) {
        for (RegionMetrics rm : admin.getRegionMetrics(sn)) {
          System.out.println("REGION " + rm.getNameAsString() + " storefiles " + rm.getStoreFileCount() + " size "
            + rm.getStoreFileSize() + " uncompressed " + rm.getUncompressedStoreFileSize());
        }
      }
      // read back one quarter row (also checks the layout); the RS is restarted before any measured run
      try (Table t = c.getTable(c7)) {
        Result r = t.get(new Get(Bytes.toBytes("qtr-00")));
        long vb = 0; for (Cell cell : r.rawCells()) vb += cell.getValueLength();
        System.out.println("qtr-00 read back: cells " + r.size() + " value bytes " + vb);
      }
    }
    System.out.println("LOAD DONE in " + (System.currentTimeMillis() - t0) + " ms");
    System.exit(0);
  }
}
