/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous (order 19).
 * B3c client program PeerSizeProbe (as amended, A7). Not upstream code. Compiled against the run's
 * distribution lib/ (+ lib/client-facing-thirdparty for log4j); the run's conf dir is first on the classpath.
 *   java PeerSizeProbe add <id> <target> <timeoutSec>      -> PAD line, RESULT line
 *   java PeerSizeProbe update <id> <target> <timeoutSec>   -> PAD line, RESULT line
 *   java PeerSizeProbe list                                -> LISTPEER lines (replaces shell list_peers, A7)
 *   java PeerSizeProbe procs                               -> PROC lines (replaces shell list_procedures, A7)
 */
import java.io.StringReader;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.replication.ReplicationPeerConfigUtil;
import org.apache.hadoop.hbase.replication.ReplicationPeerConfig;
import org.apache.hadoop.hbase.replication.ReplicationPeerDescription;
import org.apache.hbase.thirdparty.com.google.gson.stream.JsonReader;
import org.apache.hbase.thirdparty.com.google.gson.stream.JsonToken;

public class PeerSizeProbe {

  static final String CLUSTER_KEY = "localhost:22181:/hbase-dummy-peer"; // B3c step 1

  static ReplicationPeerConfig cfg(int v) {
    char[] cs = new char[v];
    Arrays.fill(cs, 'x');
    return ReplicationPeerConfig.newBuilder().setClusterKey(CLUSTER_KEY)
      .putConfiguration("pad", new String(cs)).build();
  }

  /** Same loop as B2c: v = target, v += target - len until toByteArray(cfg).length == target. */
  static ReplicationPeerConfig sized(String id, int target) {
    int v = target;
    ReplicationPeerConfig c = null;
    int len = -1;
    for (int i = 0; i < 10; i++) {
      c = cfg(v);
      len = ReplicationPeerConfigUtil.toByteArray(c).length;
      if (len == target) {
        break;
      }
      v += target - len;
    }
    System.out.println("PAD\tid=" + id + "\ttarget=" + target + "\tv=" + v + "\tL=" + len
      + "\tpredFile=" + (len + 20) + "\tclusterKey=" + c.getClusterKey());
    return c;
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    int depth = 0;
    for (Throwable x = t; x != null && depth < 10; x = x.getCause(), depth++) {
      String m = String.valueOf(x.getMessage());
      if (m.length() > 400) {
        m = m.substring(0, 400) + "...(" + m.length() + " chars)";
      }
      sb.append(x.getClass().getName()).append(": ").append(m).append(" <- ");
    }
    return sb.toString().replace('\n', ' ').replace('\t', ' ');
  }

  public static void main(String[] args) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String mode = args[0];
    try (Connection conn = ConnectionFactory.createConnection(conf);
      Admin admin = conn.getAdmin()) {
      if (mode.equals("add") || mode.equals("update")) {
        String id = args[1];
        int target = Integer.parseInt(args[2]);
        int timeoutSec = Integer.parseInt(args[3]);
        ReplicationPeerConfig c = sized(id, target);
        long t0 = System.nanoTime();
        String res;
        try {
          if (mode.equals("add")) {
            admin.addReplicationPeerAsync(id, c, false).get(timeoutSec, TimeUnit.SECONDS);
          } else {
            admin.updateReplicationPeerConfigAsync(id, c).get(timeoutSec, TimeUnit.SECONDS);
          }
          res = "OK";
        } catch (TimeoutException e) {
          res = "TIMEOUT " + chain(e);
        } catch (Throwable e) {
          res = "EXC " + chain(e);
        }
        long ms = (System.nanoTime() - t0) / 1_000_000;
        System.out.println("RESULT\tmode=" + mode + "\tid=" + id + "\ttarget=" + target + "\tms=" + ms
          + "\t" + res);
      } else if (mode.equals("list")) {
        List<ReplicationPeerDescription> ps = admin.listReplicationPeers();
        for (ReplicationPeerDescription p : ps) {
          String pad = p.getPeerConfig().getConfiguration().get("pad");
          System.out.println("LISTPEER\tid=" + p.getPeerId() + "\tenabled=" + p.isEnabled()
            + "\tpadLen=" + (pad == null ? -1 : pad.length()) + "\tL="
            + ReplicationPeerConfigUtil.toByteArray(p.getPeerConfig()).length);
        }
        System.out.println("LISTPEER-COUNT\t" + ps.size());
      } else if (mode.equals("procs")) {
        String json = admin.getProcedures();
        System.out.println("PROCS-JSON-CHARS\t" + json.length());
        JsonReader r = new JsonReader(new StringReader(json));
        r.beginArray();
        int n = 0;
        while (r.hasNext()) {
          r.beginObject();
          String pid = "?", cls = "?", state = "?", parent = "-";
          while (r.hasNext()) {
            String name = r.nextName();
            if (r.peek() == JsonToken.STRING
              && (name.equals("procId") || name.equals("className") || name.equals("state")
                || name.equals("parentId"))) {
              String val = r.nextString();
              if (name.equals("procId")) {
                pid = val;
              } else if (name.equals("className")) {
                cls = val.substring(val.lastIndexOf('.') + 1);
              } else if (name.equals("state")) {
                state = val;
              } else {
                parent = val;
              }
            } else {
              r.skipValue();
            }
          }
          r.endObject();
          n++;
          System.out.println("PROC\tpid=" + pid + "\tparent=" + parent + "\tclass=" + cls
            + "\tstate=" + state);
        }
        r.endArray();
        System.out.println("PROC-COUNT\t" + n);
      }
    }
  }
}
