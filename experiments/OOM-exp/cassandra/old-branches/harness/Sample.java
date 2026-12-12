// old-branches JMX sampler (JMX only, shipped local JMX port 7199). One line per tick into <outDir>/samples.csv:
// heap used / committed / max (max = Runtime.maxMemory() = the JVM's default direct limit when MaxDirectMemorySize is
// unset), JDK direct BufferPool MemoryUsed / Count, Cassandra ConnectedNativeClients.
//   java Sample <jmxPort> <intervalMs> <outDir>
import javax.management.*;
import javax.management.openmbean.CompositeData;
import javax.management.remote.*;
import java.io.*;

public class Sample {
    static MBeanServerConnection mbs; static JMXConnector jc; static String url;
    static Object attr(String on, String a) { try { return mbs.getAttribute(new ObjectName(on), a); } catch (Exception e) { return null; } }
    static long lng(Object o) { return o == null ? -1 : ((Number) o).longValue(); }
    static void connect() {
        try { if (jc != null) jc.close(); } catch (Exception e) {}
        try { jc = JMXConnectorFactory.connect(new JMXServiceURL(url)); mbs = jc.getMBeanServerConnection(); } catch (Exception e) { jc = null; mbs = null; }
    }
    public static void main(String[] a) throws Exception {
        url = "service:jmx:rmi:///jndi/rmi://127.0.0.1:" + a[0] + "/jmxrmi";
        long iv = Long.parseLong(a[1]); File out = new File(a[2]);
        PrintWriter csv = new PrintWriter(new FileWriter(new File(out, "samples.csv"), true), true);
        csv.println("epoch_ms,heap_used,heap_committed,heap_max,direct_used,direct_count,connected_clients,connected_clients_uc");
        while (true) {
            long t = System.currentTimeMillis();
            if (mbs == null) connect();
            StringBuilder sb = new StringBuilder().append(t);
            if (mbs != null) {
                Object hm = attr("java.lang:type=Memory", "HeapMemoryUsage");
                if (hm == null) { mbs = null; sb.append(",NA,NA,NA,NA,NA,NA,NA"); }
                else {
                    CompositeData c = (CompositeData) hm;
                    sb.append(',').append(lng(c.get("used"))).append(',').append(lng(c.get("committed"))).append(',').append(lng(c.get("max")));
                    sb.append(',').append(lng(attr("java.nio:type=BufferPool,name=direct", "MemoryUsed")));
                    sb.append(',').append(lng(attr("java.nio:type=BufferPool,name=direct", "Count")));
                    sb.append(',').append(lng(attr("org.apache.cassandra.metrics:type=Client,name=connectedNativeClients", "Value")));
                    sb.append(',').append(lng(attr("org.apache.cassandra.metrics:type=Client,name=ConnectedNativeClients", "Value")));
                }
            } else sb.append(",NA,NA,NA,NA,NA,NA,NA");
            csv.println(sb);
            long sl = iv - (System.currentTimeMillis() - t);
            if (sl > 0) Thread.sleep(sl);
        }
    }
}
