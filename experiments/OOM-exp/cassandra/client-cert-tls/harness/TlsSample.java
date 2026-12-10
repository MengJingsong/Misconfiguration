// client-cert-tls sampler (copy of A17 B13Sample, class renamed; JMX only). One line per tick into <outDir>/samples.csv.
// U_F = java.nio BufferPool direct MemoryUsed (JDK reservation limited by MaxDirectMemorySize).
// networking pool: Size, UsedSize, OverflowSize, Capacity, Misses, Hits; K = Size - OverflowSize (computed later).
//   java TlsSample <jmxPort> <intervalMs> <outDir>
import javax.management.*;
import javax.management.openmbean.CompositeData;
import javax.management.remote.*;
import java.io.*;

public class TlsSample {
    static MBeanServerConnection mbs; static JMXConnector jc; static String url;
    static Object attr(String on, String a) { try { return mbs.getAttribute(new ObjectName(on), a); } catch (Exception e) { return null; } }
    static long lng(Object o) { return o == null ? -1 : ((Number) o).longValue(); }
    static void connect() {
        try { if (jc != null) jc.close(); } catch (Exception e) {}
        try { jc = JMXConnectorFactory.connect(new JMXServiceURL(url)); mbs = jc.getMBeanServerConnection(); } catch (Exception e) { jc = null; mbs = null; }
    }
    static final String M = "org.apache.cassandra.metrics:";
    static final String NP = M + "type=BufferPool,scope=networking,name=";
    static final String CP = M + "type=BufferPool,scope=chunk-cache,name=";
    static final String[][] COLS = {
        {"direct_used", "java.nio:type=BufferPool,name=direct", "MemoryUsed"},
        {"direct_count", "java.nio:type=BufferPool,name=direct", "Count"},
        {"direct_capacity", "java.nio:type=BufferPool,name=direct", "TotalCapacity"},
        {"net_size", NP + "Size", "Value"},
        {"net_used", NP + "UsedSize", "Value"},
        {"net_overflow", NP + "OverflowSize", "Value"},
        {"net_capacity", NP + "Capacity", "Value"},
        {"net_misses", NP + "Misses", "Count"},
        {"net_hits", NP + "Hits", "Count"},
        {"cc_size", CP + "Size", "Value"},
        {"cc_overflow", CP + "OverflowSize", "Value"},
        {"requests_size", M + "type=Client,name=RequestsSize", "Value"},
        {"connected_clients", M + "type=Client,name=ConnectedNativeClients", "Value"},
        {"paused_conns", M + "type=Client,name=PausedConnections", "Value"},
        {"req_dispatched", M + "type=Client,name=RequestDispatched", "Count"},
        {"timed_out_before_proc", M + "type=Client,name=TimedOutBeforeProcessing", "Count"},
        {"bytes_sent", M + "type=ClientMessageSize,name=BytesSent", "Count"},
        {"ntr_active", M + "type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=ActiveTasks", "Value"},
        {"ntr_pending", M + "type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=PendingTasks", "Value"},
        {"ntr_completed", M + "type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=CompletedTasks", "Value"},
        {"read_count", M + "type=ClientRequest,scope=Read,name=Latency", "Count"},
    };
    public static void main(String[] a) throws Exception {
        url = "service:jmx:rmi:///jndi/rmi://127.0.0.1:" + a[0] + "/jmxrmi";
        long iv = Long.parseLong(a[1]); File out = new File(a[2]);
        PrintWriter csv = new PrintWriter(new FileWriter(new File(out, "samples.csv"), true), true);
        StringBuilder h = new StringBuilder("epoch_ms,heap_used");
        for (String[] c : COLS) h.append(',').append(c[0]);
        csv.println(h);
        while (true) {
            long t = System.currentTimeMillis();
            if (mbs == null) connect();
            StringBuilder sb = new StringBuilder().append(t);
            if (mbs != null) {
                Object hm = attr("java.lang:type=Memory", "HeapMemoryUsage");
                long hu = hm == null ? -1 : lng(((CompositeData) hm).get("used"));
                long du = lng(attr(COLS[0][1], COLS[0][2]));
                if (du < 0 && hu < 0) { mbs = null; }
                sb.append(',').append(hu);
                for (String[] c : COLS) sb.append(',').append(lng(attr(c[1], c[2])));
            } else { sb.append(",NA"); for (String[] c : COLS) sb.append(",NA"); }
            csv.println(sb);
            long sl = iv - (System.currentTimeMillis() - t);
            if (sl > 0) Thread.sleep(sl);
        }
    }
}
