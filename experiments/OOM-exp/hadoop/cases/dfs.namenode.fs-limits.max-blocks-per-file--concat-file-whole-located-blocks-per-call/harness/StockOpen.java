import java.io.File;
import java.net.URI;
import java.security.PrivilegedExceptionAction;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataInputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.security.UserGroupInformation;

/**
 * B9 arm ST (design §2.5): the stock read path with client defaults unchanged. c threads, each with its own
 * UserGroupInformation.createRemoteUser("attacker") and FileSystem.newInstance (its own IPC connection), loop
 * fs.open(path).close(). One JSON line per call: conn, ms, outcome (OK or exception class + message).
 * Usage: StockOpen <fsUri> <path> <c> <closeFile>
 */
public class StockOpen {
  static synchronized void log(String ev, String kv) {
    System.out.println("{\"t\":" + System.currentTimeMillis() + ",\"ev\":\"" + ev + "\"" + (kv.isEmpty() ? "" : "," + kv) + "}");
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    final URI uri = new URI(a[0]); final Path p = new Path(a[1]); int c = Integer.parseInt(a[2]); final File close = new File(a[3]);
    log("start", "\"c\":" + c + ",\"path\":\"" + p + "\"");
    for (int i = 0; i < c; i++) {
      final int id = i;
      Thread t = new Thread(() -> {
        try {
          UserGroupInformation ugi = UserGroupInformation.createRemoteUser("attacker");
          FileSystem fs = ugi.doAs((PrivilegedExceptionAction<FileSystem>) () -> FileSystem.newInstance(uri, new Configuration()));
          while (!close.exists()) {
            long t0 = System.currentTimeMillis(); String res;
            try { FSDataInputStream in = fs.open(p); in.close(); res = "\"ok\":true"; }
            catch (Throwable e) {
              Throwable r = e; while (r.getCause() != null) r = r.getCause();
              res = "\"ok\":false,\"exc\":\"" + e.getClass().getName() + "\",\"root\":\"" + r.getClass().getName() + "\",\"msg\":\""
                  + String.valueOf(e.getMessage()).replace('"', '\'').replace('\n', ' ').substring(0, Math.min(200, String.valueOf(e.getMessage()).length())) + "\"";
            }
            log("call", "\"conn\":" + id + ",\"ms\":" + (System.currentTimeMillis() - t0) + "," + res);
          }
        } catch (Throwable e) { log("thread_error", "\"conn\":" + id + ",\"err\":\"" + e + "\""); }
      });
      t.setDaemon(true); t.start();
    }
    while (!close.exists()) Thread.sleep(200);
    log("end", "");
    System.exit(0);
  }
}
