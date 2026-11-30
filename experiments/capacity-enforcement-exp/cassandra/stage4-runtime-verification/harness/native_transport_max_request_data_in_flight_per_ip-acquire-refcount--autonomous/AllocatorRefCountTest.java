/*
 * Stage-4 harness, order 70 (case native_transport_max_request_data_in_flight_per_ip-acquire-refcount--autonomous),
 * B2e with S4-A2 and S4-A7. Not upstream code.
 */
package org.apache.cassandra.transport;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.After;
import org.junit.BeforeClass;
import org.junit.Test;

import com.codahale.metrics.Snapshot;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.net.ResourceLimits.Outcome;

import static org.junit.Assert.assertTrue;

public class AllocatorRefCountTest
{
    static final long[] LS = { 600L, 1048576L, 67108864L };
    static InetAddress ip;

    @BeforeClass
    public static void setup() throws Exception
    {
        DatabaseDescriptor.daemonInitialization();
        ip = InetAddress.getByName("127.0.0.2");
    }

    @After
    public void tearDown()
    {
        ClientResourceLimits.setEndpointLimit(3000000000L);
        ClientResourceLimits.setGlobalLimit(5000000000L);
    }

    static ClientResourceLimits.Allocator get()
    {
        return ClientResourceLimits.getAllocatorForEndpoint(ip);
    }

    static int refCount(ClientResourceLimits.Allocator a) throws Exception
    {
        Field f = ClientResourceLimits.Allocator.class.getDeclaredField("refCount");
        f.setAccessible(true);
        return ((AtomicInteger) f.get(a)).get();
    }

    static boolean acquire(ClientResourceLimits.Allocator a) throws Exception
    {
        Method m = ClientResourceLimits.Allocator.class.getDeclaredMethod("acquire");
        m.setAccessible(true);
        return (Boolean) m.invoke(a);
    }

    static long ipMax()
    {
        Snapshot s = ClientResourceLimits.getCurrentIpUsage();
        return s.getMax();
    }

    static long global()
    {
        return ClientResourceLimits.getCurrentGlobalUsage();
    }

    static void limits(long L, long G)
    {
        ClientResourceLimits.setEndpointLimit(L);
        ClientResourceLimits.setGlobalLimit(G);
    }

    static void check(List<String> fails, boolean ok, String what)
    {
        System.out.printf("CHECK %s %s%n", ok ? "PASS" : "FAIL", what);
        if (!ok) fails.add(what);
    }

    @Test
    public void sharingWhileLive() throws Exception
    {
        List<String> fails = new ArrayList<>();
        for (long L : LS)
        {
            limits(L, 10 * L);
            System.out.printf("READ test=sharingWhileLive L=%d start global=%d%n", L, global());
            ClientResourceLimits.Allocator a = get();
            int rcA = refCount(a);
            ClientResourceLimits.Allocator b = get();
            int rcB = refCount(a);
            Outcome oa = a.tryAllocate(L);
            Outcome ob = b.tryAllocate(1);
            System.out.printf("READ test=sharingWhileLive L=%d refAfterA=%d same=%b refAfterB=%d a.tryAllocate(L)=%s b.tryAllocate(1)=%s global=%d ipMaxLive=%d%n",
                              L, rcA, a == b, rcB, oa, ob, global(), ipMax());
            if (ob == Outcome.SUCCESS) b.release(1);
            b.release();
            int rcAfterB = refCount(a);
            if (oa == Outcome.SUCCESS) a.release(L);
            a.release();
            int rcEnd = refCount(a);
            boolean acq = acquire(a);
            int rcAfterAcq = refCount(a);
            ClientResourceLimits.Allocator c = get();
            boolean fresh = c != a;
            int rcC = refCount(c);
            c.release();
            System.out.printf("READ test=sharingWhileLive L=%d refAfterBRelease=%d refEnd=%d acquireRetired=%b refAfterAcquire=%d nextGetIsNew=%b refNew=%d global=%d%n",
                              L, rcAfterB, rcEnd, acq, rcAfterAcq, fresh, rcC, global());
            check(fails, rcA == 1 && rcB == 2 && a == b, "L=" + L + " shared while live");
            check(fails, oa == Outcome.SUCCESS && ob == Outcome.INSUFFICIENT_ENDPOINT, "L=" + L + " one budget");
            check(fails, rcAfterB == 1 && rcEnd == -1 && !acq && rcAfterAcq == -1, "L=" + L + " retired: -1, acquire false");
            check(fails, fresh, "L=" + L + " next get after retire is a new allocator");
            check(fails, global() == 0, "L=" + L + " global back to 0");
        }
        assertTrue(fails.toString(), fails.isEmpty());
    }

    @Test
    public void reconnectGenerations() throws Exception
    {
        List<String> fails = new ArrayList<>();
        for (long L : LS)
        {
            limits(L, 10 * L);
            System.out.printf("READ test=reconnectGenerations L=%d start global=%d%n", L, global());
            List<ClientResourceLimits.Allocator> gens = new ArrayList<>();
            List<Outcome> held = new ArrayList<>();
            try
            {
                for (int g = 1; g <= 3; g++)
                {
                    ClientResourceLimits.Allocator a = get();
                    int rc = refCount(a);
                    Outcome o1 = a.tryAllocate(L);
                    held.add(o1);
                    gens.add(a);
                    Outcome o2 = a.tryAllocate(1);
                    if (o2 == Outcome.SUCCESS) a.release(1);
                    long ipLive = ipMax();
                    long gl1 = global();
                    a.release();
                    int rcAfter = refCount(a);
                    long ipAfter = ipMax();
                    long gl = global();
                    boolean distinct = true;
                    for (int j = 0; j < gens.size() - 1; j++) distinct &= gens.get(j) != a;
                    long sumEp = 0;
                    for (ClientResourceLimits.Allocator x : gens) sumEp += x.endpointUsing();
                    System.out.printf("READ test=reconnectGenerations L=%d g=%d refOnGet=%d tryAllocate(L)=%s tryAllocate(1)=%s globalLive=%d ipMaxLive=%d refAfterRelease=%d ipMaxAfterRelease=%d global=%d globalOverL=%.3f sumEndpointUsing=%d distinctFromEarlier=%b%n",
                                      L, g, rc, o1, o2, gl1, ipLive, rcAfter, ipAfter, gl, (double) gl / L, sumEp, distinct);
                    check(fails, o1 == Outcome.SUCCESS, "L=" + L + " g=" + g + " tryAllocate(L) SUCCESS");
                    check(fails, o2 == Outcome.INSUFFICIENT_ENDPOINT, "L=" + L + " g=" + g + " tryAllocate(1) INSUFFICIENT_ENDPOINT");
                    check(fails, distinct, "L=" + L + " g=" + g + " allocator distinct");
                    check(fails, gl == g * L && sumEp == g * L, "L=" + L + " g=" + g + " global == g*L");
                    check(fails, ipLive >= 0.8 * L && ipLive <= 1.25 * L, "L=" + L + " g=" + g + " ipMax live ~ L");
                    check(fails, ipAfter == 0, "L=" + L + " g=" + g + " ipMax after release 0");
                    check(fails, rcAfter == -1, "L=" + L + " g=" + g + " refCount -1 after release");
                }
            }
            finally
            {
                for (int j = 0; j < gens.size(); j++)
                    if (held.get(j) == Outcome.SUCCESS) gens.get(j).release(L);
            }
            System.out.printf("READ test=reconnectGenerations L=%d cleanup global=%d%n", L, global());
        }
        assertTrue(fails.toString(), fails.isEmpty());
    }

    @Test
    public void anchorKeepsCap() throws Exception
    {
        List<String> fails = new ArrayList<>();
        for (long L : LS)
        {
            limits(L, 10 * L);
            System.out.printf("READ test=anchorKeepsCap L=%d start global=%d%n", L, global());
            ClientResourceLimits.Allocator anchor = get();
            long allocated = 0;
            try
            {
                for (int g = 1; g <= 3; g++)
                {
                    ClientResourceLimits.Allocator a = get();
                    int rc = refCount(a);
                    Outcome o1 = a.tryAllocate(L);
                    if (o1 == Outcome.SUCCESS) allocated += L;
                    Outcome o2 = null;
                    if (g == 1) { o2 = a.tryAllocate(1); if (o2 == Outcome.SUCCESS) a.release(1); }
                    long ipLive = ipMax();
                    a.release();
                    int rcAfter = refCount(anchor);
                    long ipAfter = ipMax();
                    long gl = global();
                    System.out.printf("READ test=anchorKeepsCap L=%d g=%d same=%b refOnGet=%d tryAllocate(L)=%s tryAllocate(1)=%s ipMaxLive=%d refAfterRelease=%d ipMaxAfterRelease=%d global=%d globalOverL=%.3f%n",
                                      L, g, a == anchor, rc, o1, o2, ipLive, rcAfter, ipAfter, gl, (double) gl / L);
                    check(fails, a == anchor, "L=" + L + " g=" + g + " same as anchor");
                    check(fails, g == 1 ? o1 == Outcome.SUCCESS && o2 == Outcome.INSUFFICIENT_ENDPOINT : o1 == Outcome.INSUFFICIENT_ENDPOINT,
                          "L=" + L + " g=" + g + " outcomes");
                    check(fails, gl == L, "L=" + L + " g=" + g + " global stays L");
                    check(fails, ipLive >= 0.8 * L && ipLive <= 1.25 * L && ipAfter >= 0.8 * L && ipAfter <= 1.25 * L,
                          "L=" + L + " g=" + g + " ipMax ~ L live and after");
                }
            }
            finally
            {
                if (allocated > 0) anchor.release(allocated);
                anchor.release();
            }
            System.out.printf("READ test=anchorKeepsCap L=%d cleanup global=%d anchorRef=%d%n", L, global(), refCount(anchor));
        }
        assertTrue(fails.toString(), fails.isEmpty());
    }

    @Test
    public void globalStillBinds() throws Exception
    {
        List<String> fails = new ArrayList<>();
        for (long L : LS)
        {
            long G = L + L / 2;
            limits(L, G);
            System.out.printf("READ test=globalStillBinds L=%d G=%d start global=%d%n", L, G, global());
            ClientResourceLimits.Allocator a1 = get();
            Outcome o11 = a1.tryAllocate(L);
            Outcome o12 = a1.tryAllocate(1);
            if (o12 == Outcome.SUCCESS) a1.release(1);
            a1.release();
            ClientResourceLimits.Allocator a2 = get();
            Outcome o21 = a2.tryAllocate(L);
            if (o21 == Outcome.SUCCESS) a2.release(L);
            Outcome o22 = a2.tryAllocate(L / 2);
            long gl = global();
            System.out.printf("READ test=globalStillBinds L=%d G=%d g1.tryAllocate(L)=%s g1.tryAllocate(1)=%s distinct=%b g2.tryAllocate(L)=%s g2.tryAllocate(L/2)=%s global=%d globalOverL=%.3f%n",
                              L, G, o11, o12, a1 != a2, o21, o22, gl, (double) gl / L);
            a2.release();
            if (o11 == Outcome.SUCCESS) a1.release(L);
            if (o22 == Outcome.SUCCESS) a2.release(L / 2);
            System.out.printf("READ test=globalStillBinds L=%d cleanup global=%d%n", L, global());
            check(fails, o11 == Outcome.SUCCESS && o12 == Outcome.INSUFFICIENT_ENDPOINT, "L=" + L + " g1 outcomes");
            check(fails, a1 != a2, "L=" + L + " g2 new allocator");
            check(fails, o21 == Outcome.INSUFFICIENT_GLOBAL && o22 == Outcome.SUCCESS, "L=" + L + " g2 global binds");
            check(fails, gl == G, "L=" + L + " global == 1.5L");
        }
        assertTrue(fails.toString(), fails.isEmpty());
    }
}
