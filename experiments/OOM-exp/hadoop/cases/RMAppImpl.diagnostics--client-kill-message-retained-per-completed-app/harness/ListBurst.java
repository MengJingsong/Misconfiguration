// U11 A-LIST driver (case file §2.5, OC-237). c threads, each with its own UGI ("reader", a distinct RPC connection)
// and ApplicationClientProtocol proxy, released together by a barrier; each makes one getApplications() (all states,
// no limit). One line per call: thread start_ms latency_ms OK|ERR reports response_bytes [error].
// Args: <c> <tag>
import java.security.PrivilegedExceptionAction;
import java.util.concurrent.CyclicBarrier;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.yarn.api.ApplicationClientProtocol;
import org.apache.hadoop.yarn.api.protocolrecords.GetApplicationsRequest;
import org.apache.hadoop.yarn.api.protocolrecords.GetApplicationsResponse;
import org.apache.hadoop.yarn.api.protocolrecords.impl.pb.GetApplicationsResponsePBImpl;
import org.apache.hadoop.yarn.client.ClientRMProxy;
import org.apache.hadoop.yarn.conf.YarnConfiguration;

public class ListBurst {
  public static void main(String[] a) throws Exception {
    final int c = Integer.parseInt(a[0]); final String tag = a[1];
    final Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    final CyclicBarrier bar = new CyclicBarrier(c);
    Thread[] ts = new Thread[c];
    for (int k = 0; k < c; k++) {
      final int kk = k;
      ts[k] = new Thread(() -> {
        String line;
        long t0 = 0;
        try {
          UserGroupInformation ugi = UserGroupInformation.createRemoteUser("reader");
          final ApplicationClientProtocol p = ugi.doAs((PrivilegedExceptionAction<ApplicationClientProtocol>)
              () -> ClientRMProxy.createRMProxy(conf, ApplicationClientProtocol.class));
          bar.await();
          t0 = System.currentTimeMillis();
          GetApplicationsResponse r = ugi.doAs((PrivilegedExceptionAction<GetApplicationsResponse>)
              () -> p.getApplications(GetApplicationsRequest.newInstance()));
          long t1 = System.currentTimeMillis();
          int n = r.getApplicationList().size();
          int bytes = ((GetApplicationsResponsePBImpl) r).getProto().getSerializedSize();
          line = tag + " t" + kk + " " + t0 + " " + (t1 - t0) + " OK " + n + " " + bytes;
        } catch (Throwable t) {
          String s = String.valueOf(t.getMessage());
          line = tag + " t" + kk + " " + t0 + " " + (System.currentTimeMillis() - t0) + " ERR -1 -1 " + t.getClass().getName()
              + ": " + s.substring(0, Math.min(300, s.length())).replace('\n', ' ');
        }
        synchronized (System.out) { System.out.println(line); System.out.flush(); }
      });
      ts[k].start();
    }
    for (Thread t : ts) t.join();
    System.exit(0);
  }
}
