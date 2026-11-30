import javax.management.*;
import javax.management.openmbean.CompositeData;
import javax.management.remote.*;

// Polls java.lang:type=Memory HeapMemoryUsage.used every <ms> over local JMX; prints "epoch_ms used_bytes".
public class HeapPoll
{
    public static void main(String[] a) throws Exception
    {
        long ms = a.length > 0 ? Long.parseLong(a[0]) : 500;
        JMXConnector c = JMXConnectorFactory.connect(new JMXServiceURL("service:jmx:rmi:///jndi/rmi://127.0.0.1:7199/jmxrmi"));
        MBeanServerConnection m = c.getMBeanServerConnection();
        ObjectName on = new ObjectName("java.lang:type=Memory");
        while (true)
        {
            CompositeData d = (CompositeData) m.getAttribute(on, "HeapMemoryUsage");
            System.out.println(System.currentTimeMillis() + " " + d.get("used"));
            System.out.flush();
            Thread.sleep(ms);
        }
    }
}
