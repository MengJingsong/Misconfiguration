import java.net.URI;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

/** U6 data setup (design §2.5), run as the NameNode's superuser (the node user) after safe mode is OFF:
 *  /oc28/d with 1,000 subdirectories named printf('%04d', i) + 251 x 'x' (255 ASCII bytes), /oc28/e empty,
 *  /user/victim owned by victim. Default umask 022 -> drwxr-xr-x (world-readable). One FileSystem.
 *  Prints the checks: listStatus(/oc28/d).length and the first entry's name length. */
public class MkTree {
  public static void main(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(new URI(a[0]), new Configuration());
    StringBuilder pad = new StringBuilder();
    for (int j = 0; j < 251; j++) pad.append('x');
    long t0 = System.currentTimeMillis();
    for (int i = 0; i < 1000; i++) {
      if (!fs.mkdirs(new Path("/oc28/d/" + String.format("%04d", i) + pad))) throw new RuntimeException("mkdirs " + i);
    }
    fs.mkdirs(new Path("/oc28/e"));
    fs.mkdirs(new Path("/user/victim"));
    fs.setOwner(new Path("/user/victim"), "victim", null);
    FileStatus[] l = fs.listStatus(new Path("/oc28/d"));
    System.out.println("mktree_ms " + (System.currentTimeMillis() - t0));
    System.out.println("listStatus(/oc28/d).length " + l.length);
    System.out.println("first name length " + l[0].getPath().getName().length() + " owner " + l[0].getOwner()
        + " group " + l[0].getGroup() + " perm " + l[0].getPermission());
    System.out.println("/oc28/d " + fs.getFileStatus(new Path("/oc28/d")).getPermission()
        + " /oc28/e children " + fs.listStatus(new Path("/oc28/e")).length
        + " /user/victim owner " + fs.getFileStatus(new Path("/user/victim")).getOwner());
    if (l.length != 1000 || l[0].getPath().getName().length() != 255) { System.out.println("CHECK FAILED"); System.exit(1); }
    fs.close();
  }
}
