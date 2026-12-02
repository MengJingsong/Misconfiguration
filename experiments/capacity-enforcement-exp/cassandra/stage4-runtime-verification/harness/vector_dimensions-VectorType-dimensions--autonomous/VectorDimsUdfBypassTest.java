package org.apache.cassandra.db.guardrails;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.Test;

import org.apache.cassandra.cql3.functions.types.TypeCodec;
import org.apache.cassandra.db.marshal.FloatType;
import org.apache.cassandra.db.marshal.VectorType;
import org.apache.cassandra.transport.ProtocolVersion;
import org.apache.cassandra.transport.messages.ResultMessage;
import org.apache.cassandra.utils.JavaDriverUtils;

public class VectorDimsUdfBypassTest extends GuardrailTester
{
    static final int[] DIMS = { 16, 17, 1_000, 1_000_000 };
    static final int BIG = 50_000_000;                 // codec-only (step 2), no CQL round trip
    static final com.sun.management.ThreadMXBean TMX =
        (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

    static long alloc() { return TMX.getThreadAllocatedBytes(Thread.currentThread().getId()); }

    @Test
    public void run() throws Throwable
    {
        long k0 = alloc(); byte[] kb = new byte[4_000_000]; long kd = alloc() - k0;   // instrument check (2026-12-02 amendment)
        System.out.printf("KNOWN new byte[4000000] alloc=%d len=%d%n", kd, kb.length);
        execute(systemClientState, "CREATE TABLE IF NOT EXISTS " + keyspace() + ".base (k int PRIMARY KEY)");
        execute(systemClientState, "INSERT INTO " + keyspace() + ".base (k) VALUES (0)");
        int[][] settings = { { 8, 16 }, { 500, 1000 }, { -1, -1 } };   // {warn, fail}; {500, 1000} added by the 2026-12-02 amendment (B2b)
        for (int[] s : settings)
        {
            Guardrails.instance.setVectorDimensionsThreshold(s[0], s[1]);
            String tag = s[1] < 0 ? "off" : "f" + s[1];
            for (int d : DIMS) measure(tag, d, true);
            measure(tag, BIG, false);
        }
        Guardrails.instance.setVectorDimensionsThreshold(-1, -1);
    }

    private void measure(String tag, int d, boolean cql) throws Throwable
    {
        // 1. the operand stored at cql3/functions/types/VectorType.java:36
        org.apache.cassandra.cql3.functions.types.VectorType dt =
            (org.apache.cassandra.cql3.functions.types.VectorType)
            JavaDriverUtils.driverType(VectorType.getInstance(FloatType.instance, d));
        TypeCodec<Object> codec = JavaDriverUtils.codecFor(dt);

        // 2. codec heap use on this thread
        String emptyOutcome = "ok";
        long a = alloc();
        try { codec.serialize(new ArrayList<Float>(), ProtocolVersion.CURRENT); }
        catch (NoSuchElementException e) { emptyOutcome = "NoSuchElementException"; }
        long serEmpty = alloc() - a;

        long serFull = -1, deser = -1, serFullLen = -1;
        if (cql)
        {
            a = alloc();
            ByteBuffer out = codec.serialize(Collections.nCopies(d, 0.0f), ProtocolVersion.CURRENT);
            serFull = alloc() - a; serFullLen = out.remaining();
            ByteBuffer in = ByteBuffer.allocate(4 * d);
            a = alloc();
            List<?> l = (List<?>) codec.deserialize(in, ProtocolVersion.CURRENT);
            deser = alloc() - a;
            if (l.size() != d) throw new AssertionError("size " + l.size());
        }

        // 3. positive control: same D as a table column, ordinary user
        String table;
        try { execute(userClientState, "CREATE TABLE " + keyspace() + ".tpc_" + tag + "_" + d + " (k int PRIMARY KEY, v vector<float, " + d + ">)"); table = "created"; }
        catch (GuardrailViolatedException e) { table = "REJECTED"; }

        // 4. same D in a UDF signature, ordinary user, end to end through CQL
        String fn = "created", retLen = "-", argSize = "-";
        if (cql)
        {
            String mk = keyspace() + ".mk_" + tag + "_" + d, sz = keyspace() + ".sz_" + tag + "_" + d;
            try
            {
                execute(userClientState, "CREATE FUNCTION " + mk + "() CALLED ON NULL INPUT RETURNS vector<float, " + d + "> LANGUAGE java AS 'return Collections.nCopies(" + d + ", 0.0f);'");
                execute(userClientState, "CREATE FUNCTION " + sz + "(x vector<float, " + d + ">) CALLED ON NULL INPUT RETURNS int LANGUAGE java AS 'return x == null ? 0 : x.size();'");
                ResultMessage.Rows r = (ResultMessage.Rows) execute(userClientState, "SELECT " + mk + "() FROM " + keyspace() + ".base WHERE k = 0");
                retLen = String.valueOf(r.result.rows.get(0).get(0).remaining());
                r = (ResultMessage.Rows) execute(userClientState, "SELECT " + sz + "(?) FROM " + keyspace() + ".base WHERE k = 0",
                                                 Collections.singletonList(ByteBuffer.allocate(4 * d)));
                argSize = String.valueOf(r.result.rows.get(0).get(0).getInt(0));
            }
            catch (GuardrailViolatedException e) { fn = "REJECTED"; }
        }

        System.out.printf("RESULT th=%s D=%d dims@36=%d valueLen=%d serEmpty=%d(%s) serFull=%d serFullLen=%d deser=%d table=%s udf=%s udfRetLen=%s udfArgSize=%s%n",
                          tag, d, dt.getDimensions(), codec.serializedSize(), serEmpty, emptyOutcome, serFull, serFullLen, deser, table, fn, retLen, argSize);
    }
}
