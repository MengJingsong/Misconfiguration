// hbase:B11 stage-2 client (design §2.6). Public stock 2.6.7 client API only (ConnectionFactory, Table.put, Admin, scans).
// Client settings are the shipped client defaults (rpc timeout 60 s, 15 retries) except in `probe` (below).
//
// Modes:
//   create <table> <regions>                         table with family f, DisabledRegionSplitPolicy, pre-split into
//                                                    <regions> by row prefix "%05d" (no split during a run)
//   seq <table> <n> <content> <count> <gapS> <stop>  one connection; <count> single-row Puts of n cells f:q<i> = one
//                                                    shared 1 MiB value; <gapS> s between puts; stops early on <stop>
//   burst <table> <threads> <n> <content> <seconds> <regions> <stop> [MBps]
//                                                    each thread its own Connection; back-to-back puts of n cells to
//                                                    distinct rows spread over <regions>; optional total byte-rate cap
//   fillbc <table> <GiB> <threads>                   writes <GiB> of 1-cell 1 MiB rows (random42), 8 rows per Table.put(List)
//   flushwait <table>                                Admin.flush, then waits until the compaction state is NONE (≥ 30 s quiet)
//   scan <table> <threads>                           full scan of every region in parallel (cache-on-read, Scan default)
//   fillms <table> <regions> <MiBPerRegion> <threads> rows of one 1 MiB cell, <MiBPerRegion> per region, no flush
//   small <table> <row>                              one small cell (the victim's row)
//   probe <table> <row> <stop>                       victim: Get of a small row every 1 s (retries 1, rpc/op timeout 5 s)
// Content: random42 (java.util.Random(42).nextBytes, = order 56's value), zero, text ('a' x 1 MiB).
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.CompactionState;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionLocator;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.util.Bytes;

public class B11Put {
  static final int MIB = 1 << 20;
  static final byte[] F = Bytes.toBytes("f");

  static void log(String s) {
    System.out.println(System.currentTimeMillis() + " " + s);
    System.out.flush();
  }

  static byte[] value(String content) {
    byte[] v = new byte[MIB];
    if ("random42".equals(content)) new Random(42).nextBytes(v);
    else if ("text".equals(content)) java.util.Arrays.fill(v, (byte) 'a');
    else if (!"zero".equals(content)) throw new IllegalArgumentException(content);
    return v;
  }

  static Put put(byte[] row, int n, byte[] v) {
    Put p = new Put(row);
    for (int i = 0; i < n; i++) p.addColumn(F, Bytes.toBytes("q" + i), v);
    return p;
  }

  static String exc(Throwable t) {
    String m = String.valueOf(t).replace('\n', ' ');
    return m.length() > 400 ? m.substring(0, 400) : m;
  }

  static String row(int region, String rest) {
    return String.format("%05d-%s", region, rest);
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String mode = a[0];
    if ("probe".equals(mode)) {
      conf.setInt("hbase.client.retries.number", 1);
      conf.setInt("hbase.rpc.timeout", 5000);
      conf.setInt("hbase.client.operation.timeout", 5000);
    }
    switch (mode) {
      case "create": create(conf, a[1], Integer.parseInt(a[2])); break;
      case "seq": seq(conf, a[1], Integer.parseInt(a[2]), a[3], Integer.parseInt(a[4]), Double.parseDouble(a[5]), new File(a[6])); break;
      case "burst": burst(conf, a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4], Integer.parseInt(a[5]),
          Integer.parseInt(a[6]), new File(a[7]), a.length > 8 ? Double.parseDouble(a[8]) : 0); break;
      case "fillbc": fill(conf, a[1], (long) (Double.parseDouble(a[2]) * 1024), 16, Integer.parseInt(a[3])); break;
      case "fillms": fill(conf, a[1], (long) Integer.parseInt(a[2]) * Integer.parseInt(a[3]), Integer.parseInt(a[2]), Integer.parseInt(a[4])); break;
      case "flushwait": flushwait(conf, a[1]); break;
      case "scan": scan(conf, a[1], Integer.parseInt(a[2])); break;
      case "small":
        try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(a[1]))) {
          tb.put(new Put(Bytes.toBytes(a[2])).addColumn(F, Bytes.toBytes("q"), Bytes.toBytes("small-victim-value")));
          log("SMALL " + a[1] + " " + a[2]);
        }
        break;
      case "probe": probe(conf, a[1], a[2], new File(a[3])); break;
      default: throw new IllegalArgumentException(mode);
    }
    System.exit(0);
  }

  static void create(Configuration conf, String t, int regions) throws Exception {
    try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
      TableName tn = TableName.valueOf(t);
      TableDescriptorBuilder b = TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
        .setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy");
      if (regions > 1) {
        byte[][] splits = new byte[regions - 1][];
        for (int i = 1; i < regions; i++) splits[i - 1] = Bytes.toBytes(String.format("%05d", i));
        ad.createTable(b.build(), splits);
      } else {
        ad.createTable(b.build());
      }
      log("CREATED " + t + " regions=" + regions);
    }
  }

  static void seq(Configuration conf, String t, int n, String content, int count, double gap, File stop) throws Exception {
    byte[] v = value(content);
    try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(t))) {
      // warm-up: region location of the table (a 1-byte put), so put 0 measures only the large call
      tb.put(new Put(Bytes.toBytes("warmup")).addColumn(F, Bytes.toBytes("w"), new byte[1]));
      log("WARMUP ok table=" + t + " n=" + n + " content=" + content + " count=" + count + " gap=" + gap);
      int ok = 0, err = 0;
      for (int i = 0; i < count && !stop.exists(); i++) {
        Put p = put(Bytes.toBytes(String.format("s%06d", i)), n, v);
        long t0 = System.currentTimeMillis();
        try {
          tb.put(p);
          ok++;
          log("PUT " + i + " OK start=" + t0 + " ms=" + (System.currentTimeMillis() - t0));
        } catch (Throwable e) {
          err++;
          log("PUT " + i + " ERR start=" + t0 + " ms=" + (System.currentTimeMillis() - t0) + " " + exc(e));
        }
        if (gap > 0) Thread.sleep((long) (gap * 1000));
      }
      log("DONE ok=" + ok + " err=" + err);
    }
  }

  static void burst(Configuration conf, String t, int threads, int n, String content, int seconds, int regions, File stop,
      double mbps) throws Exception {
    byte[] v = value(content);
    long end = System.currentTimeMillis() + 1000L * seconds;
    AtomicLong okBytes = new AtomicLong(), okN = new AtomicLong(), errN = new AtomicLong();
    long t00 = System.currentTimeMillis();
    double perPut = (double) n * MIB;
    List<Thread> ths = new ArrayList<>();
    for (int k = 0; k < threads; k++) {
      final int tid = k;
      Thread th = new Thread(() -> {
        try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(t))) {
          tb.put(new Put(Bytes.toBytes(row(tid % regions, "warmup-" + tid))).addColumn(F, Bytes.toBytes("w"), new byte[1]));
          log("T" + tid + " WARMUP ok");
          for (int i = 0; System.currentTimeMillis() < end && !stop.exists(); i++) {
            if (mbps > 0) {   // shared byte-rate cap: wait until the total sent so far is within the rate
              while (true) {
                double el = (System.currentTimeMillis() - t00) / 1000.0;
                if ((okBytes.get() + perPut) / 1e6 <= mbps * el || System.currentTimeMillis() >= end) break;
                Thread.sleep(5);
              }
            }
            int reg = (i * threads + tid) % regions;
            Put p = put(Bytes.toBytes(row(reg, String.format("t%02d-%07d", tid, i))), n, v);
            long t0 = System.currentTimeMillis();
            try {
              tb.put(p);
              okN.incrementAndGet(); okBytes.addAndGet((long) perPut);
              if (n > 1 || i % 500 == 0) log("T" + tid + " PUT " + i + " OK region=" + reg + " start=" + t0 + " ms=" + (System.currentTimeMillis() - t0));
            } catch (Throwable e) {
              errN.incrementAndGet();
              log("T" + tid + " PUT " + i + " ERR start=" + t0 + " ms=" + (System.currentTimeMillis() - t0) + " " + exc(e));
            }
          }
        } catch (Throwable e) {
          log("T" + tid + " FATAL " + exc(e));
        }
      });
      th.start();
      ths.add(th);
    }
    while (true) {
      boolean alive = false;
      for (Thread th : ths) alive |= th.isAlive();
      if (!alive) break;
      Thread.sleep(10000);
      double el = (System.currentTimeMillis() - t00) / 1000.0;
      log("PROGRESS ok=" + okN.get() + " err=" + errN.get() + " MB=" + okBytes.get() / 1000000 + " MBps=" + String.format("%.1f", okBytes.get() / 1e6 / el));
    }
    double el = (System.currentTimeMillis() - t00) / 1000.0;
    log("DONE ok=" + okN.get() + " err=" + errN.get() + " MB=" + okBytes.get() / 1000000 + " s=" + el
      + " MBps=" + String.format("%.2f", okBytes.get() / 1e6 / el));
  }

  // rows of one 1 MiB cell; mib rows in total, spread evenly over `regions` row prefixes; batches of 8 rows
  static void fill(Configuration conf, String t, long mib, int regions, int threads) throws Exception {
    byte[] v = value("random42");
    AtomicLong done = new AtomicLong();
    long t00 = System.currentTimeMillis();
    List<Thread> ths = new ArrayList<>();
    for (int k = 0; k < threads; k++) {
      final int tid = k;
      Thread th = new Thread(() -> {
        try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(t))) {
          List<Put> batch = new ArrayList<>();
          for (long i = tid; i < mib; i += threads) {
            int reg = (int) (i % regions);
            batch.add(new Put(Bytes.toBytes(row(reg, String.format("%09d", i / regions)))).addColumn(F, Bytes.toBytes("q"), v));
            if (batch.size() == 8) { tb.put(batch); done.addAndGet(batch.size()); batch.clear(); }
          }
          if (!batch.isEmpty()) { tb.put(batch); done.addAndGet(batch.size()); }
        } catch (Throwable e) {
          log("T" + tid + " FATAL " + exc(e));
        }
      });
      th.start();
      ths.add(th);
    }
    for (Thread th : ths) th.join();
    log("FILL " + t + " rows=" + done.get() + " of " + mib + " regions=" + regions + " s=" + (System.currentTimeMillis() - t00) / 1000.0);
  }

  static void flushwait(Configuration conf, String t) throws Exception {
    try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
      TableName tn = TableName.valueOf(t);
      long t0 = System.currentTimeMillis();
      ad.flush(tn);
      log("FLUSHED " + t + " s=" + (System.currentTimeMillis() - t0) / 1000.0);
      long quietSince = 0;
      while (true) {
        CompactionState cs = ad.getCompactionState(tn);
        long now = System.currentTimeMillis();
        if (cs == CompactionState.NONE) { if (quietSince == 0) quietSince = now; if (now - quietSince >= 30000) break; }
        else quietSince = 0;
        Thread.sleep(2000);
      }
      log("COMPACTIONS-SETTLED " + t + " s=" + (System.currentTimeMillis() - t0) / 1000.0);
    }
  }

  static void scan(Configuration conf, String t, int threads) throws Exception {
    long t00 = System.currentTimeMillis();
    AtomicLong rows = new AtomicLong(), bytes = new AtomicLong();
    try (Connection c = ConnectionFactory.createConnection(conf); RegionLocator rl = c.getRegionLocator(TableName.valueOf(t))) {
      List<HRegionLocation> locs = rl.getAllRegionLocations();
      List<Thread> ths = new ArrayList<>();
      for (int k = 0; k < threads; k++) {
        final int tid = k;
        Thread th = new Thread(() -> {
          try (Table tb = c.getTable(TableName.valueOf(t))) {
            for (int r = tid; r < locs.size(); r += threads) {
              HRegionLocation l = locs.get(r);
              Scan s = new Scan().withStartRow(l.getRegion().getStartKey()).withStopRow(l.getRegion().getEndKey());
              try (ResultScanner rs = tb.getScanner(s)) {
                for (Result res : rs) { rows.incrementAndGet(); bytes.addAndGet(res.getValue(F, Bytes.toBytes("q")) == null ? 0 : MIB); }
              }
            }
          } catch (Throwable e) {
            log("T" + tid + " FATAL " + exc(e));
          }
        });
        th.start();
        ths.add(th);
      }
      for (Thread th : ths) th.join();
    }
    log("SCAN " + t + " rows=" + rows.get() + " MiB=" + bytes.get() / MIB + " s=" + (System.currentTimeMillis() - t00) / 1000.0);
  }

  static void probe(Configuration conf, String t, String row, File stop) throws Exception {
    try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(t))) {
      log("probe start user=" + org.apache.hadoop.hbase.security.User.getCurrent().getShortName());
      while (!stop.exists()) {
        long t0 = System.currentTimeMillis();
        try {
          Result r = tb.get(new Get(Bytes.toBytes(row)));
          System.out.println(t0 + " OK " + (System.currentTimeMillis() - t0) + " cells=" + r.size());
        } catch (Throwable e) {
          System.out.println(t0 + " ERR " + (System.currentTimeMillis() - t0) + " " + exc(e));
        }
        System.out.flush();
        long sl = 1000 - (System.currentTimeMillis() - t0);
        if (sl > 0) Thread.sleep(sl);
      }
      log("probe stop");
    }
  }
}
