import java.net.URI;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.*;

/** B40 (OC-127) R0(a), design §2.5: the STOCK client API sends the whole spec. SKETCH (stage 1, 2026-12-11):
 *  not compiled, not run. Run with HADOOP_USER_NAME=mallory and a client heap of -Xmx3g.
 *  One call: FileSystem.setAcl(<path>, Collections.nCopies(n, user::r-x)). DFSClient.setAcl (DFSClient.java:2794-2807)
 *  and ClientNamenodeProtocolTranslatorPB.setAcl (:1270-1281) check nothing; PBHelperClient.convertAclEntryProto
 *  (:1392-1407) builds n AclEntryProto; the IPC Client checks only response lengths (Client.java:1937).
 *  Prints the outcome class and message (expected: AclException "ACL has <n> access entries, which exceeds maximum
 *  of 32." from AclTransformation.java:323-325, i.e. the count K the late check computed). */
public class StockAcl {
  public static void main(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(new URI(a[0]), new Configuration());
    Path p = new Path(a[1]); int n = Integer.parseInt(a[2]);
    AclEntry e = new AclEntry.Builder().setScope(AclEntryScope.ACCESS).setType(AclEntryType.USER)
        .setPermission(FsAction.READ_EXECUTE).build();
    long t0 = System.currentTimeMillis();
    try {
      fs.setAcl(p, Collections.nCopies(n, e));
      System.out.println("{\"t\":" + t0 + ",\"outcome\":\"OK\",\"ms\":" + (System.currentTimeMillis() - t0) + "}");
    } catch (Throwable t) {
      String m = String.valueOf(t.getMessage()).replace('"', '\'').replace('\n', ' ');
      System.out.println("{\"t\":" + t0 + ",\"outcome\":\"" + t.getClass().getName() + "\",\"ms\":" + (System.currentTimeMillis() - t0)
          + ",\"msg\":\"" + (m.length() > 300 ? m.substring(0, 300) : m) + "\"}");
    }
    System.out.println("{\"client_heap_max\":" + Runtime.getRuntime().maxMemory() + "}");
  }
}
