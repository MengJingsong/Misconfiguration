// Test only (h13-fit.py check, not an F2 measurement): lists <dir> through RawLocalFileSystem.listStatus (the
// unpatched hadoop-common of the classpath), keeps the FileStatus[] reachable, prints HOLD <n>, sleeps <s>.
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

public class H13Probe {
  static FileStatus[] keep;
  static String[] keepNames; // as FileUtil.list's names[] during the NM's listing
  public static void main(String[] a) throws Exception {
    FileSystem raw = FileSystem.getLocal(new Configuration()).getRawFileSystem();
    keepNames = org.apache.hadoop.fs.FileUtil.list(new java.io.File(a[0]));
    keep = raw.listStatus(new Path(a[0]));
    System.out.println("HOLD " + keep.length + " " + keep[0].getPath());
    System.out.flush();
    Thread.sleep(Long.parseLong(a[1]) * 1000);
  }
}
