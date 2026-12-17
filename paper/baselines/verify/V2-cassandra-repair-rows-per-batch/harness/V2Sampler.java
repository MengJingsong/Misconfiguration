import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.MemoryUsage;

import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

/**
 * V2 sampler (adapted from C2Sampler). usage: java V2Sampler <out.csv> <stop-file> [period_ms=1000]
 * One JMX pass per period on 127.0.0.1:7199. Columns:
 *  t_ms,heap_used,old_used,old_postgc,direct_used,oversized,young_ms,old_ms,wc_<table>... (table WriteLatency Count = Local write count)
 */
public class V2Sampler
{
    static final String[] TABLES = { "ps", "psp", "ps2", "pm", "r1", "r2", "r2p", "r4", "r8" };

    static long num(MBeanServerConnection m, String bean, String attr)
    {
        try { return ((Number) m.getAttribute(new ObjectName(bean), attr)).longValue(); }
        catch (Exception e) { return -1; }
    }

    static long used(MBeanServerConnection m, String bean, String attr)
    {
        try { return MemoryUsage.from((CompositeData) m.getAttribute(new ObjectName(bean), attr)).getUsed(); }
        catch (Exception e) { return -1; }
    }

    public static void main(String[] a) throws Exception
    {
        String out = a[0];
        File stop = new File(a[1]);
        long period = a.length > 2 ? Long.parseLong(a[2]) : 1000;
        JMXServiceURL u = new JMXServiceURL("service:jmx:rmi:///jndi/rmi://127.0.0.1:7199/jmxrmi");
        boolean header = !new File(out).exists();
        try (JMXConnector c = JMXConnectorFactory.connect(u); PrintWriter w = new PrintWriter(new FileWriter(out, true), true))
        {
            MBeanServerConnection m = c.getMBeanServerConnection();
            if (header)
            {
                StringBuilder h = new StringBuilder("t_ms,heap_used,old_used,old_postgc,direct_used,oversized,young_ms,old_ms");
                for (String t : TABLES) h.append(",wc_").append(t);
                w.println(h);
            }
            while (!stop.exists())
            {
                long t0 = System.currentTimeMillis();
                try
                {
                    StringBuilder s = new StringBuilder();
                    s.append(t0).append(',').append(used(m, "java.lang:type=Memory", "HeapMemoryUsage"))
                     .append(',').append(used(m, "java.lang:type=MemoryPool,name=G1 Old Gen", "Usage"))
                     .append(',').append(used(m, "java.lang:type=MemoryPool,name=G1 Old Gen", "CollectionUsage"))
                     .append(',').append(num(m, "java.nio:type=BufferPool,name=direct", "MemoryUsed"))
                     .append(',').append(num(m, "org.apache.cassandra.metrics:type=CommitLog,name=OverSizedMutations", "Count"))
                     .append(',').append(num(m, "java.lang:type=GarbageCollector,name=G1 Young Generation", "CollectionTime"))
                     .append(',').append(num(m, "java.lang:type=GarbageCollector,name=G1 Old Generation", "CollectionTime"));
                    for (String t : TABLES)
                        s.append(',').append(num(m, "org.apache.cassandra.metrics:type=Table,keyspace=v2,scope=" + t + ",name=WriteLatency", "Count"));
                    w.println(s);
                }
                catch (Exception e)
                {
                    w.println(t0 + ",ERR " + e);
                    if (e instanceof java.io.IOException) return;
                }
                long d = period - (System.currentTimeMillis() - t0);
                if (d > 0) Thread.sleep(d);
            }
        }
    }
}
