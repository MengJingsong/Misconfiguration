// Stage-4 setup check (order 60, 2026-12-05, A11): prints every sub-cluster in the federation state store with its state
// and last heartbeat, read through FederationStateStoreFacade (no cache). Run: java -cp <dir>:$(hadoop classpath) scstate.ScState
package scstate;

import java.util.Map;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.server.federation.store.records.SubClusterId;
import org.apache.hadoop.yarn.server.federation.store.records.SubClusterInfo;
import org.apache.hadoop.yarn.server.federation.utils.FederationStateStoreFacade;

public class ScState {
  public static void main(String[] args) throws Exception {
    YarnConfiguration conf = new YarnConfiguration();
    conf.setInt(YarnConfiguration.FEDERATION_CACHE_TIME_TO_LIVE_SECS, 0);
    FederationStateStoreFacade f = FederationStateStoreFacade.getInstance(conf);
    Map<SubClusterId, SubClusterInfo> all = f.getSubClusters(false);
    for (SubClusterInfo i : all.values()) {
      System.out.println("SCSTATE " + i.getSubClusterId() + " state=" + i.getState() + " lastHeartBeat="
          + i.getLastHeartBeat() + " now=" + System.currentTimeMillis() + " active=" + i.getState().isActive());
    }
    System.out.println("SCSTATE count=" + all.size());
    System.exit(0);
  }
}
