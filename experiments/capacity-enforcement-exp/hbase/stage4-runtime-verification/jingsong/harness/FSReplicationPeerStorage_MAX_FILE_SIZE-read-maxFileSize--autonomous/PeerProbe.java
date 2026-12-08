/*
 * Stage-4 client probe (capacity-enforcement-exp, HBase, order 18), cluster tier B3a (as amended A5).
 * Not upstream code. Usage: java -cp "<hbase classpath>:." PeerProbe add|remove|addbig|list <peerId> [timeoutSec]
 *   add <id>     addReplicationPeerAsync(id, {endpoint=VerifyWALEntriesReplicationEndpoint}, disabled).get(timeout)
 *   remove <id>  wait (<= 30 s) until the peer is listed, then removeReplicationPeer(id)
 *   addbig <id>  as add, plus configuration "pad" sized so toByteArray(cfg) lies in [M-11, M], M = 16 MiB
 * Prints one "RESULT ..." line with epoch milliseconds.
 */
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

public class PeerProbe {
  static final String EP = "org.apache.hadoop.hbase.replication.VerifyWALEntriesReplicationEndpoint";
  static final long M = 16L * 1024 * 1024;

  static ReplicationPeerConfig cfg(int pad) {
    if (pad < 0) {
      return ReplicationPeerConfig.newBuilder().setReplicationEndpointImpl(EP).build();
    }
    StringBuilder sb = new StringBuilder(pad);
    for (int i = 0; i < pad; i++) {
      sb.append('a');
    }
    return ReplicationPeerConfig.newBuilder().setReplicationEndpointImpl(EP)
      .putConfiguration("pad", sb.toString()).build();
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    for (Throwable c = t; c != null; c = c.getCause()) {
      String m = String.valueOf(c.getMessage()).replace('\n', ' ');
      if (m.length() > 300) {
        m = m.substring(0, 300) + "...";
      }
      sb.append(c.getClass().getSimpleName()).append(": ").append(m).append(" | ");
    }
    return sb.toString();
  }

  static boolean listed(Admin admin, String id) throws Exception {
    List<ReplicationPeerDescription> ps = admin.listReplicationPeers();
    for (ReplicationPeerDescription p : ps) {
      if (p.getPeerId().equals(id)) {
        return true;
      }
    }
    return false;
  }

  public static void main(String[] args) throws Exception {
    String cmd = args[0];
    String id = args.length > 1 ? args[1] : "";
    int timeout = args.length > 2 ? Integer.parseInt(args[2]) : 60;
    Configuration conf = HBaseConfiguration.create();
    long t0 = System.currentTimeMillis();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      String res;
      try {
        switch (cmd) {
          case "add":
          case "addbig": {
            ReplicationPeerConfig pc = cfg(-1);
            String extra = "";
            if (cmd.equals("addbig")) {
              int base = ReplicationPeerConfigUtil.toByteArray(cfg(0)).length;
              int n = (int) (M - base - 32);
              int size = ReplicationPeerConfigUtil.toByteArray(cfg(n)).length;
              n += (int) ((M - 6) - size);
              size = ReplicationPeerConfigUtil.toByteArray(cfg(n)).length;
              while (size < M - 11) {
                n++;
                size = ReplicationPeerConfigUtil.toByteArray(cfg(n)).length;
              }
              pc = cfg(n);
              extra = " n=" + n + " D=" + size;
            }
            t0 = System.currentTimeMillis();
            try {
              admin.addReplicationPeerAsync(id, pc, false).get(timeout, TimeUnit.SECONDS);
              res = "OK" + extra;
            } catch (TimeoutException e) {
              res = "TIMEOUT" + extra;
            }
            break;
          }
          case "remove": {
            boolean seen = false;
            for (int i = 0; i < 30 && !(seen = listed(admin, id)); i++) {
              Thread.sleep(1000);
            }
            if (!seen) {
              res = "NOT_LISTED_AFTER_30s";
            } else {
              admin.removeReplicationPeer(id);
              res = "OK listed_after_ms=" + (System.currentTimeMillis() - t0);
            }
            break;
          }
          case "list": {
            StringBuilder sb = new StringBuilder();
            for (ReplicationPeerDescription p : admin.listReplicationPeers()) {
              sb.append(p.getPeerId()).append(',');
            }
            res = "OK [" + sb + "]";
            break;
          }
          default:
            res = "BADCMD";
        }
      } catch (Throwable t) {
        res = "EXC " + chain(t);
      }
      long t1 = System.currentTimeMillis();
      System.out.println("RESULT " + cmd + " " + id + " " + res + " t0=" + t0 + " t1=" + t1 + " ms="
        + (t1 - t0));
    }
  }
}
