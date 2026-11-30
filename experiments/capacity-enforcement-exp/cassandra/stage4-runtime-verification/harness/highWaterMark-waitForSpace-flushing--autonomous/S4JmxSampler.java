// Stage-4 instrument for order 180: samples networking BufferPool UsedSize/OverflowSize and the JDK direct pool every period ms.
// usage: java S4JmxSampler <jmxPort> <periodMs> <outFile>   (runs until killed)
import javax.management.*; import javax.management.remote.*; import java.io.*;
public class S4JmxSampler {
  public static void main(String[] a) throws Exception {
    JMXConnector c = JMXConnectorFactory.connect(new JMXServiceURL("service:jmx:rmi:///jndi/rmi://127.0.0.1:" + a[0] + "/jmxrmi"));
    MBeanServerConnection m = c.getMBeanServerConnection();
    ObjectName used = new ObjectName("org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=UsedSize");
    ObjectName over = new ObjectName("org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=OverflowSize");
    ObjectName direct = new ObjectName("java.nio:type=BufferPool,name=direct");
    long period = Long.parseLong(a[1]);
    try (PrintWriter w = new PrintWriter(new FileWriter(a[2], true), true)) {
      w.println("epoch_ms used_size overflow_size direct_memory_used");
      while (true) {
        long t = System.currentTimeMillis();
        w.println(t + " " + m.getAttribute(used, "Value") + " " + m.getAttribute(over, "Value") + " " + m.getAttribute(direct, "MemoryUsed"));
        long s = period - (System.currentTimeMillis() - t); if (s > 0) Thread.sleep(s);
      }
    }
  }
}
