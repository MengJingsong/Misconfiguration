import java.util.Set;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

/**
 * Order 137 stage-4 instrument (amendment S4-A4): one JMX client that samples every
 * periodMs and prints one line per sample:
 *   epochMs pending active completed totalBlocked droppedSample tableReads
 * Attributes: Sampler pool PendingTasks/ActiveTasks/CompletedTasks (Value), TotalBlockedTasks (Count),
 * DroppedMessage _SAMPLE Dropped (Count), Table ce137.t ReadLatency (Count). -1 = not readable.
 * Usage: java Poll137 <host:port> <periodMs> <seconds>
 */
public class Poll137
{
    static final String TP = "org.apache.cassandra.metrics:type=ThreadPools,path=internal,scope=Sampler,name=";

    static long get(MBeanServerConnection c, String name, String attr)
    {
        try
        {
            Object v = c.getAttribute(new ObjectName(name), attr);
            return ((Number) v).longValue();
        }
        catch (Exception e)
        {
            return -1;
        }
    }

    public static void main(String[] args) throws Exception
    {
        String hp = args[0];
        long period = Long.parseLong(args[1]);
        long seconds = Long.parseLong(args[2]);
        JMXServiceURL url = new JMXServiceURL("service:jmx:rmi:///jndi/rmi://" + hp + "/jmxrmi");
        try (JMXConnector jc = JMXConnectorFactory.connect(url))
        {
            MBeanServerConnection c = jc.getMBeanServerConnection();
            Set<ObjectName> dn = c.queryNames(new ObjectName("org.apache.cassandra.metrics:type=DroppedMessage,scope=_SAMPLE,name=Dropped"), null);
            System.out.println("# dropped-bean " + dn);
            System.out.println("# epochMs pending active completed totalBlocked droppedSample tableReads");
            long end = System.currentTimeMillis() + seconds * 1000;
            long next = System.currentTimeMillis();
            while (System.currentTimeMillis() < end)
            {
                long t = System.currentTimeMillis();
                long p = get(c, TP + "PendingTasks", "Value");
                long a = get(c, TP + "ActiveTasks", "Value");
                long cmp = get(c, TP + "CompletedTasks", "Value");
                long tb = get(c, TP + "TotalBlockedTasks", "Count");
                long d = get(c, "org.apache.cassandra.metrics:type=DroppedMessage,scope=_SAMPLE,name=Dropped", "Count");
                long r = get(c, "org.apache.cassandra.metrics:type=Table,keyspace=ce137,scope=t,name=ReadLatency", "Count");
                System.out.println(t + " " + p + " " + a + " " + cmp + " " + tb + " " + d + " " + r);
                System.out.flush();
                next += period;
                long sl = next - System.currentTimeMillis();
                if (sl > 0) Thread.sleep(sl);
            }
        }
    }
}
