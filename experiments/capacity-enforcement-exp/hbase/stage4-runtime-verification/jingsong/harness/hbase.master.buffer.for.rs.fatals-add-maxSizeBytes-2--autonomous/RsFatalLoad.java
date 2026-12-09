/*
 * Stage-4 load driver for order 61 (B3a of the frozen case file, as filed except for the tag prefix argument and the
 * summary line; A4). Sends ReportRSFatalErrorRequest RPCs to the active master through the internal RPC stub, the same
 * one an aborting RegionServer uses (HRegionServer.java:2866-2869).
 * Usage: RsFatalLoad <from> <to> <payloadChars> [tagPrefix] [newClientPerCall]
 *   payload i = "#" + tagPrefix + i + "#" + 'x' * (payloadChars - tag length)
 *   newClientPerCall=1 (warm-up only, A4): every call goes through its own RpcClient, i.e. its own TCP connection, so the
 *   master's Netty event-loop threads are all started during the warm-up rather than during the measured waves.
 */
import java.util.EnumSet;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ClusterMetrics;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.ipc.RpcClient;
import org.apache.hadoop.hbase.ipc.RpcClientFactory;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.HBaseProtos;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.RegionServerStatusService;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.ReportRSFatalErrorRequest;

public class RsFatalLoad {
  public static void main(String[] args) throws Exception {
    int from = Integer.parseInt(args[0]);
    int to = Integer.parseInt(args[1]);
    int payload = Integer.parseInt(args[2]);
    String pfx = args.length > 3 ? args[3] : "";
    boolean perCall = args.length > 4 && "1".equals(args[4]);
    StringBuilder xs = new StringBuilder(payload);
    for (int i = 0; i < payload; i++) {
      xs.append('x');
    }
    String x = xs.toString();
    long t0 = System.currentTimeMillis();
    int ok = 0, fail = 0;
    String firstErr = "none";
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin a = c.getAdmin()) {
      ServerName master = a.getMaster();
      String cid = a.getClusterMetrics(EnumSet.of(ClusterMetrics.Option.CLUSTER_ID)).getClusterId();
      HBaseProtos.ServerName sn =
        ProtobufUtil.toServerName(ServerName.valueOf("fatal-load.example", 1, 1));
      RpcClient shared = perCall ? null : RpcClientFactory.createClient(conf, cid);
      try {
        RegionServerStatusService.BlockingInterface sharedStub = perCall ? null
          : RegionServerStatusService.newBlockingStub(
            shared.createBlockingRpcChannel(master, User.getCurrent(), 60000));
        for (int i = from; i < to; i++) {
          String tag = "#" + pfx + i + "#";
          String p = tag + x.substring(0, payload - tag.length());
          RpcClient own = perCall ? RpcClientFactory.createClient(conf, cid) : null;
          try {
            RegionServerStatusService.BlockingInterface stub = perCall
              ? RegionServerStatusService.newBlockingStub(
                own.createBlockingRpcChannel(master, User.getCurrent(), 60000))
              : sharedStub;
            stub.reportRSFatalError(null,
              ReportRSFatalErrorRequest.newBuilder().setServer(sn).setErrorMessage(p).build());
            ok++;
          } catch (Exception e) {
            fail++;
            if ("none".equals(firstErr)) {
              firstErr = e.toString().replace(' ', '_');
            }
          } finally {
            if (own != null) {
              own.close();
            }
          }
        }
      } finally {
        if (shared != null) {
          shared.close();
        }
      }
      System.out.println("O61LOAD master=" + master + " from=" + from + " to=" + to + " payload=" + payload
        + " prefix=" + (pfx.isEmpty() ? "-" : pfx) + " perCall=" + perCall + " ok=" + ok + " fail=" + fail + " firstErr=" + firstErr
        + " startMs=" + t0 + " endMs=" + System.currentTimeMillis());
    }
  }
}
