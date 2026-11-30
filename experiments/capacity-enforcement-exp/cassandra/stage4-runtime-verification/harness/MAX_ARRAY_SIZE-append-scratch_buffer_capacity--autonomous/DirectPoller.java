// Stage-4 harness, order 169, cluster tier (case file B3d, 2026-11-29 instrument amendment).
// One long-running JMX client: reads java.nio:type=BufferPool,name=direct MemoryUsed (and heap used) every <ms>.
// Usage: DirectPoller <host:port> <intervalMs>   ; prints "epoch_ms,direct_used,heap_used" until killed.
import java.lang.management.MemoryUsage;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public class DirectPoller
{
    public static void main(String[] args) throws Exception
    {
        String hp = args[0];
        long iv = Long.parseLong(args[1]);
        JMXServiceURL url = new JMXServiceURL("service:jmx:rmi:///jndi/rmi://" + hp + "/jmxrmi");
        try (JMXConnector c = JMXConnectorFactory.connect(url))
        {
            MBeanServerConnection s = c.getMBeanServerConnection();
            ObjectName direct = new ObjectName("java.nio:type=BufferPool,name=direct");
            ObjectName memory = new ObjectName("java.lang:type=Memory");
            while (true)
            {
                long t = System.currentTimeMillis();
                long du = (Long) s.getAttribute(direct, "MemoryUsed");
                long hu = MemoryUsage.from((CompositeData) s.getAttribute(memory, "HeapMemoryUsage")).getUsed();
                System.out.println(t + "," + du + "," + hu);
                System.out.flush();
                long sl = iv - (System.currentTimeMillis() - t);
                if (sl > 0) Thread.sleep(sl);
            }
        }
    }
}
