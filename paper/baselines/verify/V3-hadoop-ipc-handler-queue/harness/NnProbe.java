import java.net.URI;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/** C1 victim probe: a second, legitimate HDFS user. Every 1 s: getFileStatus("/"),
 *  mkdirs("/probe/<seq>"), delete("/probe/<seq>"). One line per op set:
 *  epoch_ms seq OK|ERR latency_ms [exception]. Run with HADOOP_USER_NAME=victim. */
public class NnProbe {
  public static void main(String[] a) throws Exception {
    Configuration conf = new Configuration();
    FileSystem fs = FileSystem.get(new URI(a[0]), conf);
    for (long seq = 0; ; seq++) {
      long t0 = System.currentTimeMillis();
      String res;
      try {
        fs.getFileStatus(new Path("/"));
        Path p = new Path("/probe/" + seq);
        fs.mkdirs(p);
        fs.delete(p, true);
        res = "OK " + (System.currentTimeMillis() - t0);
      } catch (Throwable e) {
        res = "ERR " + (System.currentTimeMillis() - t0) + " " + e.getClass().getName() + ": "
            + String.valueOf(e.getMessage()).replace('\n', ' ');
        if (res.length() > 300) res = res.substring(0, 300);
      }
      System.out.println(t0 + " " + seq + " " + res);
      System.out.flush();
      long left = 1000 - (System.currentTimeMillis() - t0);
      if (left > 0) Thread.sleep(left);
    }
  }
}
