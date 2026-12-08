import java.net.URI;
import java.security.PrivilegedExceptionAction;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.LocatedFileStatus;
import org.apache.hadoop.fs.PartialListing;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.RemoteIterator;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.security.UserGroupInformation;

/**
 * B30 stock-client trigger (B30 design §2.5, arms ST-D and I1-RD; S1's StockBatch with one change: a <path> argument of the
 * form @<file> sends the file's lines, e.g. the 100 distinct d/f00 ... d/f99, as the path list; <m> is then ignored).
 * S1 stock-client trigger (design §2.5, arms ST and I1-RD). Unchanged client defaults.
 * Usage: StockBatch <fsUri> <path> <m> <threads> <closeFile> [iterate(0|1)]
 * Each thread has its own UserGroupInformation.createRemoteUser("attacker") (so its own IPC connection) and its own
 * FileSystem instance; it loops: it = fs.batchedListLocatedStatusIterator(<m x path>) (the constructor makes the first
 * getBatchedListing call); with iterate=1 it walks the iterator to the end (paging with startAfter), counting listings,
 * entries and blocks, and then stops. One JSON line per call on stdout.
 */
public class StockBatch {
  static synchronized void log(String ev, String kv) {
    System.out.println("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"" + ev + "\"" + (kv.isEmpty() ? "" : "," + kv) + "}");
    System.out.flush();
  }
  static String esc(Object o) {
    String s = String.valueOf(o).replace('"', '\'').replace('\n', ' ').replace('\\', '/');
    return s.length() > 240 ? s.substring(0, 240) : s;
  }
  public static void main(String[] a) throws Exception {
    final URI uri = new URI(a[0]); final String path = a[1]; final int m = Integer.parseInt(a[2]);
    final int threads = Integer.parseInt(a[3]); final String closeFile = a[4];
    final boolean iterate = a.length > 5 && a[5].equals("1");
    final List<Path> paths = new ArrayList<>();
    if (path.startsWith("@")) {
      for (String l : java.nio.file.Files.readAllLines(java.nio.file.Paths.get(path.substring(1)))) if (!l.trim().isEmpty()) paths.add(new Path(l.trim()));
    } else for (int i = 0; i < m; i++) paths.add(new Path(path));
    log("start", "\"path\":\"" + path + "\",\"m\":" + paths.size() + ",\"threads\":" + threads + ",\"iterate\":" + iterate);
    Thread[] th = new Thread[threads];
    for (int t = 0; t < threads; t++) {
      final int id = t;
      th[t] = new Thread(() -> {
        try {
          UserGroupInformation ugi = UserGroupInformation.createRemoteUser("attacker");
          final FileSystem fs = ugi.doAs((PrivilegedExceptionAction<FileSystem>) () -> FileSystem.newInstance(uri, new Configuration()));
          while (!new java.io.File(closeFile).exists()) {
            long t0 = System.currentTimeMillis();
            try {
              RemoteIterator<PartialListing<LocatedFileStatus>> it =
                  ugi.doAs((PrivilegedExceptionAction<RemoteIterator<PartialListing<LocatedFileStatus>>>) () ->
                      ((DistributedFileSystem) fs).batchedListLocatedStatusIterator(paths));
              long t1 = System.currentTimeMillis();
              if (!iterate) {
                log("call", "\"conn\":" + id + ",\"ok\":true,\"ms\":" + (t1 - t0));
                continue;
              }
              long listings = 0, entries = 0, blocks = 0, rpcs = 1;
              while (it.hasNext()) {
                PartialListing<LocatedFileStatus> pl = it.next();
                listings++;
                for (LocatedFileStatus st : pl.get()) { entries++; blocks += st.getBlockLocations().length; }
              }
              log("iterated", "\"conn\":" + id + ",\"listings\":" + listings + ",\"entries\":" + entries + ",\"blocks\":" + blocks
                  + ",\"ms\":" + (System.currentTimeMillis() - t0));
              break;
            } catch (Throwable e) {
              Throwable r = e; while (r.getCause() != null && r.getCause() != r) r = r.getCause();
              log("call", "\"conn\":" + id + ",\"ok\":false,\"ms\":" + (System.currentTimeMillis() - t0) + ",\"err\":\""
                  + esc(e.getClass().getName() + ": " + e.getMessage()) + "\",\"root\":\"" + esc(r.getClass().getName() + ": " + r.getMessage()) + "\"");
              Thread.sleep(200);
            }
          }
        } catch (Throwable e) {
          log("thread_error", "\"conn\":" + id + ",\"err\":\"" + esc(e) + "\"");
        }
      }, "stock-" + t);
      th[t].setDaemon(true); th[t].start();
    }
    while (true) {
      boolean alive = false; for (Thread t : th) alive |= t.isAlive();
      if (!alive) { log("all_done", ""); break; }
      if (new java.io.File(closeFile).exists()) { log("close_file_seen", ""); break; }
      Thread.sleep(200);
    }
    log("end", "");
    System.exit(0);
  }
}
