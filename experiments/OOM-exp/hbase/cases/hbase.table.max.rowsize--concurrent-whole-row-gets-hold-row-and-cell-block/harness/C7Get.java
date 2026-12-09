// C7 reader (design §2.5 "C7Get"): the STOCK 2.6.7 client, default client configuration. One Connection; the region of
// every row is located first (client location cache, as any reader that has read the table before); then one thread per
// row waits on one CountDownLatch and calls table.get(new Get(row)) (whole row, all defaults), recording start, end,
// Result.size(), the sum of value bytes, or the exception class and message, and dropping the Result at once.
// --m 2 (pre-declared T-D fallback only): each thread issues its row's Get twice through AsyncTable at once.
// The main thread logs the latch time and each completion, and exits when all Gets are done or at the deadline.
// Usage: C7Get --rows full-00,full-01 [--m 1|2] [--deadline s]
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class C7Get {
  static synchronized void log(String s) { System.out.println(System.currentTimeMillis() + " " + s); System.out.flush(); }

  static String done(String row, int i, long st, Result r) {
    long vb = 0; for (Cell c : r.rawCells()) vb += c.getValueLength();
    return "GET " + row + "#" + i + " start " + st + " end " + System.currentTimeMillis() + " dt_ms " + (System.currentTimeMillis() - st)
      + " cells " + r.size() + " valueBytes " + vb;
  }

  static String fail(String row, int i, long st, Throwable e) {
    Throwable c = e; while (c instanceof CompletionException || c instanceof ExecutionException) c = c.getCause();
    String m = String.valueOf(c).replace('\n', ' ');
    return "ERR " + row + "#" + i + " start " + st + " end " + System.currentTimeMillis() + " dt_ms " + (System.currentTimeMillis() - st)
      + " " + (m.length() > 400 ? m.substring(0, 400) : m);
  }

  public static void main(String[] a) throws Exception {
    String rowsArg = null; int m = 1; long deadline = 300;
    for (int i = 0; i < a.length; i++) {
      if (a[i].equals("--rows")) rowsArg = a[++i];
      else if (a[i].equals("--m")) m = Integer.parseInt(a[++i]);
      else if (a[i].equals("--deadline")) deadline = Long.parseLong(a[++i]);
    }
    final int M = m;
    String[] rows = rowsArg.split(",");
    Configuration conf = HBaseConfiguration.create();
    TableName tn = TableName.valueOf("c7");
    Connection c = ConnectionFactory.createConnection(conf);
    AsyncConnection ac = M > 1 ? ConnectionFactory.createAsyncConnection(conf).get() : null;
    try (RegionLocator rl = c.getRegionLocator(tn)) {
      for (String r : rows) log("LOC " + r + " " + rl.getRegionLocation(Bytes.toBytes(r)).getRegion().getEncodedName()
        + " on " + rl.getRegionLocation(Bytes.toBytes(r)).getServerName());
    }
    if (ac != null) {
      AsyncTableRegionLocator arl = ac.getRegionLocator(tn);
      for (String r : rows) arl.getRegionLocation(Bytes.toBytes(r)).get();
    }
    CountDownLatch latch = new CountDownLatch(1);
    CountDownLatch fin = new CountDownLatch(rows.length * M);
    AtomicInteger ok = new AtomicInteger(), errs = new AtomicInteger();
    for (String row : rows) {
      Thread t = new Thread(() -> {
        try { latch.await(); } catch (InterruptedException e) { return; }
        if (M == 1) {
          long st = System.currentTimeMillis();
          try (Table tb = c.getTable(tn)) {
            Result r = tb.get(new Get(Bytes.toBytes(row)));
            log(done(row, 0, st, r)); ok.incrementAndGet();
            r = null;
          } catch (Throwable e) { log(fail(row, 0, st, e)); errs.incrementAndGet(); }
          fin.countDown();
        } else {
          AsyncTable<AdvancedScanResultConsumer> at = ac.getTable(tn);
          for (int i = 0; i < M; i++) {
            final int ii = i; final long st = System.currentTimeMillis();
            at.get(new Get(Bytes.toBytes(row))).whenComplete((r, e) -> {
              if (e != null) { log(fail(row, ii, st, e)); errs.incrementAndGet(); }
              else { log(done(row, ii, st, r)); ok.incrementAndGet(); }
              fin.countDown();
            });
          }
        }
      }, "get-" + row);
      t.setDaemon(true);
      t.start();
    }
    Thread.sleep(500);
    log("LATCH rows " + rows.length + " m " + M + " gets " + rows.length * M);
    latch.countDown();
    boolean all = fin.await(deadline, TimeUnit.SECONDS);
    log("END " + (all ? "all done" : "deadline") + " ok " + ok.get() + " err " + errs.get() + " of " + rows.length * M);
    Runtime.getRuntime().halt(0);
  }
}
