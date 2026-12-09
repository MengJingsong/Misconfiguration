// B32 Kerberos arm (A7) victim probe: stage 2's / C5's DnProbe (every 2 s create /user/victim/p<seq>, write 64 KiB, hflush,
// close, read back, delete; 30 s per-iteration timeout) with ONE change: the user is the Kerberos principal given as
// argument 2, logged in from the keytab of argument 3 (UserGroupInformation.loginUserFromKeytab) instead of
// HADOOP_USER_NAME=victim. Line format unchanged:
// epoch_ms seq OK|ERR|TIMEOUT total_ms create_ms write_hflush_ms close_ms read_ms delete_ms [error]
// Usage: java DnProbe hdfs://<host>:8020 victim@EXAMPLE.COM <keytab>
import java.net.URI;
import java.util.concurrent.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.security.UserGroupInformation;

public class DnProbe {
  public static void main(String[] a) throws Exception {
    Configuration conf = new Configuration();
    UserGroupInformation.setConfiguration(conf);
    UserGroupInformation.loginUserFromKeytab(a[1], a[2]);
    UserGroupInformation u = UserGroupInformation.getLoginUser();
    System.err.println("login " + u + " security=" + UserGroupInformation.isSecurityEnabled()
        + " kerberos=" + u.hasKerberosCredentials());
    final FileSystem fs = FileSystem.get(URI.create(a[0]), conf);
    final byte[] buf = new byte[65536];
    for (int k = 0; k < buf.length; k++) buf[k] = (byte) k;
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    for (long seq = 0; ; seq++) {
      final long s = seq;
      final long t0 = System.currentTimeMillis();
      final long[] ms = new long[5];
      Future<String> f = ex.submit(() -> {
        Path p = new Path("/user/victim/p" + s);
        long t = System.nanoTime();
        FSDataOutputStream o = fs.create(p, true);
        ms[0] = (System.nanoTime() - t) / 1000000; t = System.nanoTime();
        o.write(buf); o.hflush();
        ms[1] = (System.nanoTime() - t) / 1000000; t = System.nanoTime();
        o.close();
        ms[2] = (System.nanoTime() - t) / 1000000; t = System.nanoTime();
        byte[] rb = new byte[65536];
        try (FSDataInputStream in = fs.open(p)) { in.readFully(0, rb); }
        for (int k = 0; k < rb.length; k++) if (rb[k] != buf[k]) throw new RuntimeException("content mismatch at " + k);
        ms[3] = (System.nanoTime() - t) / 1000000; t = System.nanoTime();
        fs.delete(p, false);
        ms[4] = (System.nanoTime() - t) / 1000000;
        return "OK";
      });
      String res, err = "";
      try { res = f.get(30, TimeUnit.SECONDS); }
      catch (TimeoutException e) { res = "TIMEOUT"; }
      catch (ExecutionException e) { res = "ERR"; err = String.valueOf(e.getCause()).replace('\n', ' '); if (err.length() > 200) err = err.substring(0, 200); }
      long tot = System.currentTimeMillis() - t0;
      System.out.println(t0 + " " + s + " " + res + " " + tot + " " + ms[0] + " " + ms[1] + " " + ms[2] + " " + ms[3] + " " + ms[4]
          + (err.isEmpty() ? "" : " " + err));
      System.out.flush();
      long sl = 2000 - (System.currentTimeMillis() - t0);
      if (sl > 0) Thread.sleep(sl);
    }
  }
}
