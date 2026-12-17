// V2 load client (runs on P's host pc75, outside every Cassandra scope). Java driver 3.12.1 (shaded), protocol v4.
//   java V2Load schema <host>
//   java V2Load load <host> <table> <rows> <cols> <valueBytes> <inflight> <seed>
// schema: keyspace v2 (SimpleStrategy RF 2) and tables ps ps2 psp pm r1 r2 r2p r4 r8, all default options (cdc = false).
// load: for ck in 0..rows-1, for j in 1..cols: prepared "UPDATE v2.<table> SET c<j> = ? WHERE pk = 0 AND ck = ?",
// CL ONE, <inflight> in flight, random bytes from Random(seed) in a fixed order (same seed -> identical data).
// Prints one line per write: ck,col,latency_ms,ok|error.
import com.datastax.driver.core.*;
import com.datastax.driver.core.policies.*;
import com.google.common.util.concurrent.*;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class V2Load {
    static final String[] TABLES = { "ps", "ps2", "psp", "pm", "r1", "r2", "r2p", "r4", "r8" };

    static Cluster cluster(String host) {
        return Cluster.builder().addContactPoint(host).withProtocolVersion(ProtocolVersion.V4)
            .withLoadBalancingPolicy(new WhiteListPolicy(new RoundRobinPolicy(),
                Collections.singletonList(new java.net.InetSocketAddress(host, 9042))))
            .withSocketOptions(new SocketOptions().setReadTimeoutMillis(120000).setConnectTimeoutMillis(30000))
            .withRetryPolicy(FallthroughRetryPolicy.INSTANCE)
            .withoutJMXReporting().build();
    }

    public static void main(String[] a) throws Exception {
        String host = a[1];
        if (a[0].equals("schema")) {
            try (Cluster c = cluster(host); Session s = c.connect()) {
                s.execute("CREATE KEYSPACE IF NOT EXISTS v2 WITH replication = {'class':'SimpleStrategy','replication_factor':2}");
                for (String t : TABLES)
                    s.execute("CREATE TABLE IF NOT EXISTS v2." + t + " (pk int, ck int, c1 blob, c2 blob, c3 blob, c4 blob, c5 blob, c6 blob, c7 blob, c8 blob, PRIMARY KEY (pk, ck))");
                System.out.println("schema ok, agreement=" + c.getMetadata().checkSchemaAgreement());
            }
            return;
        }
        if (a[0].equals("load")) {
            String table = a[2];
            int rows = Integer.parseInt(a[3]), cols = Integer.parseInt(a[4]), size = Integer.parseInt(a[5]);
            int inflight = Integer.parseInt(a[6]); long seed = Long.parseLong(a[7]);
            try (Cluster c = cluster(host); Session s = c.connect()) {
                PreparedStatement[] ps = new PreparedStatement[cols + 1];
                for (int j = 1; j <= cols; j++) {
                    ps[j] = s.prepare("UPDATE v2." + table + " SET c" + j + " = ? WHERE pk = 0 AND ck = ?");
                    ps[j].setConsistencyLevel(ConsistencyLevel.ONE);
                }
                Semaphore sem = new Semaphore(inflight); AtomicLong err = new AtomicLong(), ok = new AtomicLong();
                Random r = new Random(seed); long t0 = System.nanoTime();
                for (int k = 0; k < rows; k++)
                    for (int j = 1; j <= cols; j++) {
                        byte[] b = new byte[size]; r.nextBytes(b);
                        sem.acquireUninterruptibly();
                        final int fk = k, fj = j; final long ts = System.nanoTime();
                        ResultSetFuture f = s.executeAsync(ps[j].bind(ByteBuffer.wrap(b), k));
                        Futures.addCallback(f, new FutureCallback<ResultSet>() {
                            public void onSuccess(ResultSet x) { ok.incrementAndGet(); System.out.println(fk + "," + fj + "," + (System.nanoTime() - ts) / 1000000 + ",ok"); sem.release(); }
                            public void onFailure(Throwable e) { err.incrementAndGet(); System.out.println(fk + "," + fj + "," + (System.nanoTime() - ts) / 1000000 + ",error " + e); sem.release(); }
                        }, MoreExecutors.directExecutor());
                    }
                sem.acquireUninterruptibly(inflight);
                System.out.println("load done table=" + table + " rows=" + rows + " cols=" + cols + " size=" + size + " seed=" + seed
                                   + " ok=" + ok.get() + " errors=" + err.get() + " s=" + (System.nanoTime() - t0) / 1000000000.0);
            }
            return;
        }
        System.out.println("usage: schema|load");
    }
}
