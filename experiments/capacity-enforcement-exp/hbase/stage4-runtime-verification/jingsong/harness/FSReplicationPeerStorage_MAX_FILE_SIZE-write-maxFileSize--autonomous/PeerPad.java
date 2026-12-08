/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous (order 17).
 * B3c client program (as amended, A7). Not upstream code.
 *   java PeerPad add <peerId> <L> <timeoutSec> <zkPort>   -> PAD line, RESULT line
 *   java PeerPad list                                     -> one LISTPEER line per peer
 */
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.replication.ReplicationPeerConfigUtil;
import org.apache.hadoop.hbase.replication.ReplicationPeerConfig;
import org.apache.hadoop.hbase.replication.ReplicationPeerDescription;

public class PeerPad {

  static ReplicationPeerConfig cfg(int n, int zkPort) {
    char[] cs = new char[n];
    Arrays.fill(cs, 'x');
    return ReplicationPeerConfig.newBuilder().setClusterKey("127.0.0.1:" + zkPort + ":/hbase-nopeer")
      .putConfiguration("pad", new String(cs)).build();
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    int depth = 0;
    for (Throwable x = t; x != null && depth < 12; x = x.getCause(), depth++) {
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
    if (args[0].equals("add")) {
      String peerId = args[1];
      int target = Integer.parseInt(args[2]);
      int timeoutSec = Integer.parseInt(args[3]);
      int zkPort = Integer.parseInt(args[4]);
      int n = Math.max(0, target - 64);
      ReplicationPeerConfig c = null;
      int len = -1;
      for (int i = 0; i < 20; i++) {
        c = cfg(n, zkPort);
        len = ReplicationPeerConfigUtil.toByteArray(c).length;
        if (len == target) {
          break;
        }
        n += target - len;
      }
      System.out.println("PAD\tpeer=" + peerId + "\tn=" + n + "\tL=" + len + "\ttarget=" + target
        + "\tpredProtoLen=" + (len + 12) + "\tpredFile=" + (len + 20) + "\tclusterKey="
        + c.getClusterKey());
      try (Connection conn = ConnectionFactory.createConnection(conf);
        Admin admin = conn.getAdmin()) {
        long t0 = System.nanoTime();
        String res;
        try {
          admin.addReplicationPeerAsync(peerId, c, false).get(timeoutSec, TimeUnit.SECONDS);
          res = "OK";
        } catch (Throwable e) {
          res = chain(e);
        }
        long ms = (System.nanoTime() - t0) / 1_000_000;
        System.out.println("RESULT\tpeer=" + peerId + "\tL=" + len + "\tms=" + ms + "\t" + res);
      }
    } else if (args[0].equals("list")) {
      try (Connection conn = ConnectionFactory.createConnection(conf);
        Admin admin = conn.getAdmin()) {
        List<ReplicationPeerDescription> ps = admin.listReplicationPeers();
        for (ReplicationPeerDescription p : ps) {
          String pad = p.getPeerConfig().getConfiguration().get("pad");
          System.out.println("LISTPEER\t" + p.getPeerId() + "\tenabled=" + p.isEnabled()
            + "\tpadLen=" + (pad == null ? -1 : pad.length()));
        }
        System.out.println("LISTPEER-COUNT\t" + ps.size());
      }
    }
  }
}
