/*
 * Stage-4 harness, order 60, cluster tier B3 sender (from the case file's B3a listing, amended A-dated: warm-up
 * report, go-file gate, per-call error count, progress lines). Sends the RPC an aborting RegionServer sends
 * (RegionServerStatusService.reportRSFatalError, HRegionServer.java:2866-2869) to the live master.
 *   java -cp <tools>:<internal classpath> RsFatalFlood <n> <size> <goFile>
 * 1. connects, sends ONE warm-up report from server "warmup-rs,16020,1" with text "warmup" (48-byte message, E=148),
 *    prints "WARMUP ok epoch=<ms>";
 * 2. waits (<= 600 s) for <goFile> to exist;
 * 3. sends n reports from "fake-rs,16020,1", each String.format("%08d", i) + (size-8) 'x', one after another;
 * 4. prints "FLOOD sent=<ok> errors=<e> start=<ms> end=<ms>" and exits 0 (exit 3 if any error).
 */
import java.io.File;
import java.util.EnumSet;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ClusterMetrics;
import org.apache.hadoop.hbase.ClusterMetrics.Option;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.ipc.RpcClient;
import org.apache.hadoop.hbase.ipc.RpcClientFactory;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.RegionServerStatusService;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.ReportRSFatalErrorRequest;
import org.apache.hbase.thirdparty.com.google.protobuf.BlockingRpcChannel;

public class RsFatalFlood {
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]);
    int size = Integer.parseInt(a[1]);
    File go = new File(a[2]);
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      ClusterMetrics cm = admin.getClusterMetrics(EnumSet.of(Option.CLUSTER_ID, Option.MASTER));
      System.out.println("MASTER " + cm.getMasterName() + " clusterId=" + cm.getClusterId());
      try (RpcClient rpc = RpcClientFactory.createClient(conf, cm.getClusterId())) {
        BlockingRpcChannel ch =
          rpc.createBlockingRpcChannel(cm.getMasterName(), User.getCurrent(), 60000);
        RegionServerStatusService.BlockingInterface stub = RegionServerStatusService.newBlockingStub(ch);
        stub.reportRSFatalError(null, ReportRSFatalErrorRequest.newBuilder()
          .setServer(ProtobufUtil.toServerName(ServerName.valueOf("warmup-rs", 16020, 1L)))
          .setErrorMessage("warmup").build());
        System.out.println("WARMUP ok epoch=" + System.currentTimeMillis());
        System.out.flush();
        long deadline = System.currentTimeMillis() + 600_000;
        while (!go.exists()) {
          if (System.currentTimeMillis() > deadline) {
            System.out.println("GO timeout");
            System.exit(4);
          }
          Thread.sleep(200);
        }
        char[] pad = new char[size];
        java.util.Arrays.fill(pad, 'x');
        ServerName fake = ServerName.valueOf("fake-rs", 16020, 1L);
        int ok = 0, err = 0;
        long start = System.currentTimeMillis();
        for (int i = 0; i < n; i++) {
          String.format("%08d", i).getChars(0, 8, pad, 0);
          try {
            stub.reportRSFatalError(null, ReportRSFatalErrorRequest.newBuilder()
              .setServer(ProtobufUtil.toServerName(fake)).setErrorMessage(new String(pad)).build());
            ok++;
          } catch (Exception e) {
            err++;
            System.out.println("ERROR i=" + i + " " + e);
          }
          if ((i + 1) % 50 == 0) {
            System.out.println("PROGRESS i=" + (i + 1) + " epoch=" + System.currentTimeMillis());
          }
        }
        System.out.println("FLOOD sent=" + ok + " errors=" + err + " start=" + start + " end="
          + System.currentTimeMillis());
        System.out.flush();
        if (err > 0) {
          System.exit(3);
        }
      }
    }
  }
}
