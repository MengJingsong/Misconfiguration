import java.net.URI;
import java.security.PrivilegedExceptionAction;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.security.UserGroupInformation;

/** C1 victim probe: a second, legitimate HDFS user. Every 1 s: getFileStatus("/"),
 *  mkdirs("/probe/<seq>"), delete("/probe/<seq>"). One line per op set:
 *  epoch_ms seq OK|ERR latency_ms [exception].
 *  Kerberos arm (2026-12-08) change from the stage-2 copy: args <uri> <principal> <keytab>; the probe logs in
 *  from the keytab (UserGroupInformation.loginUserFromKeytabAndReturnUGI) instead of HADOOP_USER_NAME=victim,
 *  prints the login user on stderr, and runs every op as that user. The op set and timing are unchanged. */
public class NnProbe {
  public static void main(String[] a) throws Exception {
    final Configuration conf = new Configuration();
    UserGroupInformation.setConfiguration(conf);
    UserGroupInformation ugi = UserGroupInformation.loginUserFromKeytabAndReturnUGI(a[1], a[2]);
    System.err.println("login " + ugi + " security=" + UserGroupInformation.isSecurityEnabled()
        + " kerberos=" + ugi.hasKerberosCredentials());
    final URI uri = new URI(a[0]);
    final FileSystem fs = ugi.doAs((PrivilegedExceptionAction<FileSystem>) () -> FileSystem.get(uri, conf));
    for (long seq = 0; ; seq++) {
      long t0 = System.currentTimeMillis();
      String res;
      final long s = seq;
      try {
        ugi.doAs((PrivilegedExceptionAction<Void>) () -> {
          fs.getFileStatus(new Path("/"));
          Path p = new Path("/probe/" + s);
          fs.mkdirs(p);
          fs.delete(p, true);
          return null;
        });
        res = "OK " + (System.currentTimeMillis() - t0);
      } catch (Throwable e) {
        Throwable c = (e instanceof java.lang.reflect.UndeclaredThrowableException && e.getCause() != null) ? e.getCause() : e;
        res = "ERR " + (System.currentTimeMillis() - t0) + " " + c.getClass().getName() + ": "
            + String.valueOf(c.getMessage()).replace('\n', ' ');
        if (res.length() > 300) res = res.substring(0, 300);
      }
      System.out.println(t0 + " " + seq + " " + res);
      System.out.flush();
      long left = 1000 - (System.currentTimeMillis() - t0);
      if (left > 0) Thread.sleep(left);
    }
  }
}
