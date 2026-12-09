// C7 readiness check before each measured run (design §2.5 "Per run"): waits until no region is in transition, every
// region of c7 (33) and victim (1) plus hbase:meta and hbase:namespace is online on a live RegionServer, and every c7
// region has exactly one store file. Prints the region count, the store file counts and sizes. Exit 0 when ready,
// 3 at the timeout. Usage: C7Wait [timeout s]
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;

public class C7Wait {
  public static void main(String[] a) throws Exception {
    long timeout = a.length > 0 ? Long.parseLong(a[0]) : 600;
    long end = System.currentTimeMillis() + timeout * 1000;
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      while (System.currentTimeMillis() < end) {
        try {
          ClusterMetrics cm = admin.getClusterMetrics(EnumSet.of(ClusterMetrics.Option.LIVE_SERVERS,
            ClusterMetrics.Option.REGIONS_IN_TRANSITION));
          int rit = cm.getRegionStatesInTransition().size();
          int c7 = 0, c7one = 0, victim = 0, meta = 0, ns = 0, total = 0;
          StringBuilder det = new StringBuilder();
          for (Map.Entry<ServerName, ServerMetrics> e : cm.getLiveServerMetrics().entrySet()) {
            for (RegionMetrics rm : admin.getRegionMetrics(e.getKey())) {
              String n = rm.getNameAsString(); total++;
              if (n.startsWith("c7,")) { c7++; if (rm.getStoreFileCount() == 1) c7one++;
                det.append(n.substring(0, Math.min(n.length(), 12))).append(" sf=").append(rm.getStoreFileCount())
                  .append(" ").append(rm.getStoreFileSize()).append("; "); }
              else if (n.startsWith("victim,")) victim++;
              else if (n.startsWith("hbase:meta,")) meta++;
              else if (n.startsWith("hbase:namespace,")) ns++;
            }
          }
          System.out.println(System.currentTimeMillis() + " rit " + rit + " regions " + total + " c7 " + c7 + " (1 sf: " + c7one
            + ") victim " + victim + " meta " + meta + " namespace " + ns);
          if (rit == 0 && c7 == 33 && c7one == 33 && victim == 1 && meta == 1 && ns == 1) {
            System.out.println("READY " + det);
            System.exit(0);
          }
        } catch (Exception e) {
          System.out.println(System.currentTimeMillis() + " not yet: " + e);
        }
        Thread.sleep(3000);
      }
    }
    System.out.println("TIMEOUT");
    System.exit(3);
  }
}
