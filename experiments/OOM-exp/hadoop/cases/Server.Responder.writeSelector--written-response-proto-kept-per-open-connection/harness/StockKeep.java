import java.io.File;
import java.io.IOException;
import java.net.URI;
import java.security.PrivilegedExceptionAction;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.BlockLocation;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.security.UserGroupInformation;

/**
 * U31 arm ST (design §2.8): the stock Hadoop client with unchanged client defaults. n UGIs
 * (UserGroupInformation.createRemoteUser("attacker") each, so one IPC connection each), par at a time; per UGI a
 * FileSystem.newInstance and two threads calling fs.getFileBlockLocations(path, 0, 10000) at once (a pipelined pair on
 * its connection); then a getFileStatus("/") every 5 s keeps every connection open (client maxidletime 10 s).
 * Control files in <cmdDir>: stop (no new UGIs), close (close every FileSystem and exit). Written: capdone-<n>, oom.
 * Usage: StockKeep <fsUri> <path> <n> <par> <cmdDir>. One JSON line per UGI.
 */
public class StockKeep {
  static synchronized void out(String s) { System.out.println(s); System.out.flush(); }
  static String esc(Object o) { String s = String.valueOf(o).replace('"', '\'').replace('\n', ' ').replace('\\', '/'); return s.length() > 200 ? s.substring(0, 200) : s; }
  public static void main(String[] a) throws Exception {
    final URI uri = new URI(a[0]); final Path p = new Path(a[1]); final int n = Integer.parseInt(a[2]); final int par = Integer.parseInt(a[3]);
    final File dir = new File(a[4]); dir.mkdirs();
    final Configuration conf = new Configuration();
    final List<Object[]> kept = Collections.synchronizedList(new ArrayList<>());
    final AtomicInteger done = new AtomicInteger(), ok = new AtomicInteger(), err = new AtomicInteger(), ka = new AtomicInteger(), kaErr = new AtomicInteger();
    ExecutorService ex = Executors.newFixedThreadPool(par), ex2 = Executors.newFixedThreadPool(par);
    out("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"start\",\"n\":" + n + ",\"par\":" + par + ",\"path\":\"" + p + "\"}");
    for (int i = 0; i < n; i++) {
      final int idx = i;
      ex.submit(() -> {
        if (new File(dir, "stop").exists() || new File(dir, "close").exists()) { done.incrementAndGet(); return null; }
        long t0 = System.currentTimeMillis(); String res;
        try {
          UserGroupInformation ugi = UserGroupInformation.createRemoteUser("attacker");
          FileSystem fs = ugi.doAs((PrivilegedExceptionAction<FileSystem>) () -> FileSystem.newInstance(uri, conf));
          Callable<Integer> c = () -> ugi.doAs((PrivilegedExceptionAction<Integer>) () -> fs.getFileBlockLocations(p, 0, 10000).length);
          Future<Integer> f2 = ex2.submit(c);
          int n1 = c.call(); int n2 = f2.get();
          kept.add(new Object[] {ugi, fs});
          ok.incrementAndGet();
          res = "\"ok\":true,\"blocks\":[" + n1 + "," + n2 + "]";
        } catch (Throwable e) {
          err.incrementAndGet();
          String m = e.getClass().getName() + ": " + e.getMessage();
          if (m.contains("OutOfMemoryError")) new File(dir, "oom").createNewFile();
          res = "\"ok\":false,\"error\":\"" + esc(m) + "\"";
        }
        out("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"ugi\",\"i\":" + idx + ",\"ms\":" + (System.currentTimeMillis() - t0) + "," + res + "}");
        if (done.incrementAndGet() == n) { out("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"capdone\",\"ok\":" + ok.get() + ",\"errors\":" + err.get() + "}"); new File(dir, "capdone-" + n).createNewFile(); }
        return null;
      });
    }
    Thread kat = new Thread(() -> {
      while (true) {
        long t0 = System.currentTimeMillis();
        Object[][] snap; synchronized (kept) { snap = kept.toArray(new Object[0][]); }
        for (Object[] k : snap) {
          try { ((UserGroupInformation) k[0]).doAs((PrivilegedExceptionAction<Object>) () -> ((FileSystem) k[1]).getFileStatus(new Path("/"))); ka.incrementAndGet(); }
          catch (Throwable e) { kaErr.incrementAndGet(); }
        }
        long left = 5000 - (System.currentTimeMillis() - t0);
        if (left > 0) try { Thread.sleep(left); } catch (InterruptedException e) { return; }
      }
    }, "keepalive");
    kat.setDaemon(true); kat.start();
    long last = 0;
    while (true) {
      Thread.sleep(200);
      if (System.currentTimeMillis() - last > 30000) { last = System.currentTimeMillis();
        out("{\"t\":" + last + ",\"ev\":\"progress\",\"done\":" + done.get() + ",\"ok\":" + ok.get() + ",\"errors\":" + err.get() + ",\"kept\":" + kept.size() + ",\"ka\":" + ka.get() + ",\"ka_errors\":" + kaErr.get() + "}"); }
      if (new File(dir, "close").exists()) {
        int c = 0; synchronized (kept) { for (Object[] k : kept) { try { ((FileSystem) k[1]).close(); c++; } catch (IOException e) { } } }
        out("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"closed\",\"fs\":" + c + "}");
        out("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"end\",\"done\":" + done.get() + ",\"ok\":" + ok.get() + ",\"errors\":" + err.get() + ",\"ka\":" + ka.get() + ",\"ka_errors\":" + kaErr.get() + "}");
        System.exit(0);
      }
    }
  }
}
