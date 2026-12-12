import java.net.URI;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.*;

/** B40 victim probe: copied from U4 (only this comment line added) (hadoop/cases/SerialNumberManager.USER--setacl-long-names-interned-forever/harness/NnProbe.java).
 *  U4 victim probe (design §2.5; U2's probe plus a short-name setAcl). Run with HADOOP_USER_NAME=victim.
 *  Every 1 s: getFileStatus("/"), mkdirs + delete /user/victim/p<seq>, setAcl(/user/victim/q, user:alice:r-x + base).
 *  One line per round: epoch_ms seq gfs <OK|ERR> ms mkdel <OK|ERR> ms acl <OK|ERR> ms [first error]. */
public class NnProbe {
  static String err = null;
  static String op(Runnable0 r) {
    long t0 = System.currentTimeMillis();
    try { r.run(); return "OK " + (System.currentTimeMillis() - t0); }
    catch (Throwable e) {
      if (err == null) { err = e.getClass().getName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' '); if (err.length() > 250) err = err.substring(0, 250); }
      return "ERR " + (System.currentTimeMillis() - t0);
    }
  }
  interface Runnable0 { void run() throws Exception; }
  public static void main(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(new URI(a[0]), new Configuration());
    Path q = new Path("/user/victim/q");
    try { fs.mkdirs(q); } catch (Throwable e) { System.out.println("# mkdirs q: " + e); }
    List<AclEntry> spec = AclEntry.parseAclSpec("user::rwx,user:alice:r-x,group::r-x,other::r-x", true);
    for (long seq = 0; ; seq++) {
      long t0 = System.currentTimeMillis(); err = null; final long s = seq;
      String g = op(() -> fs.getFileStatus(new Path("/")));
      String m = op(() -> { Path p = new Path("/user/victim/p" + s); fs.mkdirs(p); fs.delete(p, true); });
      String c = op(() -> fs.setAcl(q, spec));
      System.out.println(t0 + " " + seq + " gfs " + g + " mkdel " + m + " acl " + c + (err != null ? " " + err : ""));
      System.out.flush();
      long left = 1000 - (System.currentTimeMillis() - t0);
      if (left > 0) Thread.sleep(left);
    }
  }
}
