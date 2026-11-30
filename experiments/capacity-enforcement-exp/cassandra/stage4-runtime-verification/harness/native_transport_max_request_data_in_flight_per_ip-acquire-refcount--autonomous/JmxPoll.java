// Stage-4 harness, order 70 (S4-A3): one JVM polls the B3d gauges every 0.25 s.
// Usage: java JmxPoll <jmxPort> <out.tsv> [periodMs]
import javax.management.*;
import javax.management.remote.*;
import javax.management.openmbean.CompositeData;
import java.io.*;

public class JmxPoll {
    public static void main(String[] a) throws Exception {
        int port = Integer.parseInt(a[0]);
        long period = a.length > 2 ? Long.parseLong(a[2]) : 250;
        JMXServiceURL url = new JMXServiceURL("service:jmx:rmi:///jndi/rmi://127.0.0.1:" + port + "/jmxrmi");
        JMXConnector c = JMXConnectorFactory.connect(url);
        MBeanServerConnection m = c.getMBeanServerConnection();
        ObjectName rs = new ObjectName("org.apache.cassandra.metrics:type=Client,name=RequestsSize");
        ObjectName ip = new ObjectName("org.apache.cassandra.metrics:type=Client,name=RequestsSizeByIpDistribution");
        ObjectName cn = new ObjectName("org.apache.cassandra.metrics:type=Client,name=ConnectedNativeClients");
        ObjectName mem = new ObjectName("java.lang:type=Memory");
        ObjectName dir = new ObjectName("java.nio:type=BufferPool,name=direct");
        try (PrintWriter w = new PrintWriter(new FileWriter(a[1], true))) {
            w.println("epoch_ms\tRequestsSize\tByIpMax\tConnectedNativeClients\theapUsed\tdirectPoolUsed");
            w.flush();
            while (true) {
                long t = System.currentTimeMillis();
                w.println(t + "\t" + get(m, rs, "Value") + "\t" + get(m, ip, "Max") + "\t" + get(m, cn, "Value") + "\t"
                          + heap(m, mem) + "\t" + get(m, dir, "MemoryUsed"));
                w.flush();
                long s = period - (System.currentTimeMillis() - t);
                if (s > 0) Thread.sleep(s);
            }
        }
    }
    static String get(MBeanServerConnection m, ObjectName n, String attr) {
        try { return String.valueOf(m.getAttribute(n, attr)); } catch (Exception e) { return "NA"; }
    }
    static String heap(MBeanServerConnection m, ObjectName n) {
        try { return String.valueOf(((CompositeData) m.getAttribute(n, "HeapMemoryUsage")).get("used")); } catch (Exception e) { return "NA"; }
    }
}
