import java.net.URI;
import java.util.EnumSet;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.XAttrSetFlag;

/** C7 victim probe (design §2.5; as U2's plus a small setXAttr). Every 1 s: getFileStatus("/"),
 *  mkdirs + delete /user/victim/p<seq>, setXAttr(/user/victim/q, user.v, 10 B, CREATE|REPLACE).
 *  One line per operation: epoch_ms seq op OK|ERR latency_ms [exception]. Run with HADOOP_USER_NAME=victim. */
public class NnProbe {
  static FileSystem fs;
  interface Op { void run() throws Exception; }
  static void one(long seq, String name, Op o) {
    long t0 = System.currentTimeMillis(); String res;
    try { o.run(); res = "OK " + (System.currentTimeMillis() - t0); }
    catch (Throwable e) {
      res = "ERR " + (System.currentTimeMillis() - t0) + " " + e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ');
      if (res.length() > 300) res = res.substring(0, 300);
    }
    System.out.println(t0 + " " + seq + " " + name + " " + res); System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    fs = FileSystem.get(new URI(a[0]), new Configuration());
    final Path q = new Path("/user/victim/q");
    final byte[] v = "0123456789".getBytes("UTF-8");
    for (long seq = 0; ; seq++) {
      long t0 = System.currentTimeMillis();
      final long s = seq;
      one(seq, "stat", () -> fs.getFileStatus(new Path("/")));
      one(seq, "mkdel", () -> { Path p = new Path("/user/victim/p" + s); fs.mkdirs(p); fs.delete(p, true); });
      one(seq, "setx", () -> fs.setXAttr(q, "user.v", v, EnumSet.of(XAttrSetFlag.CREATE, XAttrSetFlag.REPLACE)));
      long left = 1000 - (System.currentTimeMillis() - t0);
      if (left > 0) Thread.sleep(left);
    }
  }
}
