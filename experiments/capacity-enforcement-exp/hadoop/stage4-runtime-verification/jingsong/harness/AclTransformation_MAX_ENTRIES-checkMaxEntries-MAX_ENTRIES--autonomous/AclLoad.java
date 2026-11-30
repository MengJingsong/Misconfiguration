/*
 * Stage-4 cluster-tier load client (B3a) for AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.
 * Usage:
 *   AclLoad mkdirs <D> <prefix>
 *   AclLoad set    <D> <k> <kDefault> <prefix>   spec(i) = user::rwx, (k-1) x user:u<j>:r--, user:x<i>:r--,
 *                                                group::r-x, other::--- [+ default user::rwx, kDefault x
 *                                                default:user:u<j>:r--, default:group::r-x, default:other::---]
 *   AclLoad modify <D> <prefix>                  modifyAclEntries(prefix/d<i>, [user:y<i>:r--])
 * Prints one ACLLOAD summary line: accepted/rejected counts, distinct messages (path stripped), first message.
 */
package o32;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.AclEntry;
import org.apache.hadoop.fs.permission.AclEntryScope;
import org.apache.hadoop.fs.permission.AclEntryType;
import org.apache.hadoop.fs.permission.FsAction;

public class AclLoad {
  static AclEntry e(AclEntryScope s, AclEntryType t, String n, FsAction a) {
    AclEntry.Builder b = new AclEntry.Builder().setScope(s).setType(t).setPermission(a);
    if (n != null) {
      b.setName(n);
    }
    return b.build();
  }

  static List<AclEntry> spec(int i, int k, int kd) {
    List<AclEntry> l = new ArrayList<>();
    l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, null, FsAction.ALL));
    for (int j = 0; j < k - 1; j++) {
      l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "u" + j, FsAction.READ));
    }
    l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "x" + i, FsAction.READ));
    l.add(e(AclEntryScope.ACCESS, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
    l.add(e(AclEntryScope.ACCESS, AclEntryType.OTHER, null, FsAction.NONE));
    if (kd > 0) {
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.USER, null, FsAction.ALL));
      for (int j = 0; j < kd; j++) {
        l.add(e(AclEntryScope.DEFAULT, AclEntryType.USER, "u" + j, FsAction.READ));
      }
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.OTHER, null, FsAction.NONE));
    }
    return l;
  }

  static String norm(IOException ex) {
    String m = ex.getClass().getSimpleName() + ": " + String.valueOf(ex.getMessage());
    int p = m.indexOf(" Path:");
    if (p >= 0) {
      m = m.substring(0, p);
    }
    int n = m.indexOf('\n');
    if (n >= 0) {
      m = m.substring(0, n);
    }
    return m.trim();
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0];
    int d = Integer.parseInt(a[1]);
    int k = 0;
    int kd = 0;
    String prefix;
    if (mode.equals("set")) {
      k = Integer.parseInt(a[2]);
      kd = Integer.parseInt(a[3]);
      prefix = a[4];
    } else {
      prefix = a[2];
    }
    FileSystem fs = FileSystem.get(new Configuration());
    int ok = 0;
    int bad = 0;
    String first = "-";
    Map<String, Integer> msgs = new TreeMap<>();
    long t0 = System.currentTimeMillis();
    for (int i = 0; i < d; i++) {
      Path p = new Path(prefix + "/d" + i);
      try {
        if (mode.equals("mkdirs")) {
          fs.mkdirs(p);
        } else if (mode.equals("set")) {
          fs.setAcl(p, spec(i, k, kd));
        } else if (mode.equals("modify")) {
          List<AclEntry> one = new ArrayList<>();
          one.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "y" + i, FsAction.READ));
          fs.modifyAclEntries(p, one);
        } else {
          throw new IllegalArgumentException(mode);
        }
        ok++;
      } catch (IOException ex) {
        bad++;
        String m = norm(ex);
        if (first.equals("-")) {
          first = m;
        }
        msgs.merge(m, 1, Integer::sum);
      }
    }
    long ms = System.currentTimeMillis() - t0;
    System.out.println("ACLLOAD mode=" + mode + " D=" + d + " k=" + k + " kDefault=" + kd + " prefix="
        + prefix + " accepted=" + ok + " rejected=" + bad + " elapsedMs=" + ms + " distinctMsgs=" + msgs
        + " firstMsg=" + first);
    fs.close();
  }
}
