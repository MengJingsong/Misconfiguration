// Stage-4 o54 (A5): the filed `update_config '<server>'`, sent as the same AdminService.updateConfiguration RPC but with
// the RPC header priority ADMIN_QOS (100 > QOS_THRESHOLD 10), so the RegionServer dispatches it to the priority executor
// instead of the full general queue it is changing (updateConfiguration has no @QosPriority: NORMAL_QOS -> general
// queue -> CallQueueTooBigException while the queue is at its limit). Usage: UpdateConf <host,port,startcode>
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.client.ClusterConnection;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.ipc.HBaseRpcController;
import org.apache.hadoop.hbase.shaded.protobuf.generated.AdminProtos;
public class UpdateConf {
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 3);
    try (Connection c = ConnectionFactory.createConnection(conf)) {
      ClusterConnection cc = (ClusterConnection) c;
      ServerName sn = ServerName.valueOf(a[0]);
      AdminProtos.AdminService.BlockingInterface admin = cc.getAdmin(sn);
      HBaseRpcController ctl = cc.getRpcControllerFactory().newController();
      ctl.setPriority(HConstants.ADMIN_QOS);
      long t0 = System.currentTimeMillis();
      admin.updateConfiguration(ctl, AdminProtos.UpdateConfigurationRequest.getDefaultInstance());
      long t1 = System.currentTimeMillis();
      System.out.println("UPDATECONF OK server=" + sn + " priority=" + ctl.getPriority() + " rpcMs=" + (t1 - t0)
        + " epoch=" + t1 / 1000.0);
    }
  }
}
