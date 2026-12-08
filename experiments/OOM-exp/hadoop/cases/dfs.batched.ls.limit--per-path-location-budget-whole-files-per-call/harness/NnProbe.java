import java.net.URI;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/** S1 victim probe (copied unchanged from B9) (U6 copy, as C1, U2): every 1 s getFileStatus("/"), mkdirs + delete /user/victim/p<seq>.
 *  One line per op set: epoch_ms seq OK|ERR latency_ms [exception]. Run with HADOOP_USER_NAME=victim. */
public class NnProbe {
  public static void main(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(new URI(a[0]), new Configuration());
    for (long seq = 0; ; seq++) {
      long t0 = System.currentTimeMillis(); String res;
      try {
        fs.getFileStatus(new Path("/"));
        Path p = new Path("/user/victim/p" + seq);
        fs.mkdirs(p); fs.delete(p, true);
        res = "OK " + (System.currentTimeMillis() - t0);
      } catch (Throwable e) {
        res = "ERR " + (System.currentTimeMillis() - t0) + " " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
        if (res.length() > 300) res = res.substring(0, 300);
      }
      System.out.println(t0 + " " + seq + " " + res); System.out.flush();
      long left = 1000 - (System.currentTimeMillis() - t0);
      if (left > 0) Thread.sleep(left);
    }
  }
}
