package a18.ledger;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

/**
 * Dependency-free test harness. Groups (first argument):
 * unit | disable-explicit-gc | breaker | static &lt;MODE&gt; | bench-off | bench-d1 | all-unit-names
 */
public final class LedgerTests {

    static final long KiB = 1024, MiB = 1024 * 1024;
    static int pass, fail;
    static final List<String> failures = new ArrayList<String>();
    static volatile Object keep;   // keeps holders strongly reachable (no reachabilityFence on JDK 8)
    static File tmpRoot;

    public static void main(String[] args) throws Exception {
        String group = args.length > 0 ? args[0] : "unit";
        tmpRoot = new File(System.getProperty("a18.test.tmp", System.getProperty("java.io.tmpdir")),
                "a18-ledger-test-" + Config.pid());
        tmpRoot.mkdirs();
        System.out.println("== a18-ledger tests: group=" + group + " java=" + System.getProperty("java.version")
                + " vm=" + System.getProperty("java.vm.name") + " gc=" + gcNames() + " xmx=" + Runtime.getRuntime().maxMemory());
        if (group.equals("unit")) {
            t01_modesAndRoles();
            t02_accountingAndIdempotence();
            t03_scopesAndOwners();
            t04_phantomRelease();
            t05_whenFullDrain();
            t06_whenFullReclaimer();
            t07_whenFullGatedGcAndBoundedWait();
            t08_whenFullGateClosed();
            t09_refusalLogAndCsv();
            t10_d14PauseThenClose();
            t11_d14ResumeAndTiesAndRateLimit();
            t12_persitePartitionVsD1();
            t13_externalsInSum();
            t14_transferPooledChunk();
            t15_batch();
            t16_thrower();
            t17_sizes();
            t18_stressSingleSum();
            t19_stressPerFamily();
            t20_offInstance();
            t22_erratum();
            t21_diagDump();
        } else if (group.equals("disable-explicit-gc")) {
            t30_disableExplicitGc();
        } else if (group.equals("breaker")) {
            t40_breaker();
        } else if (group.equals("static")) {
            t50_staticMode(Mode.parse(args[1]));
        } else if (group.equals("bench-off")) {
            t50_staticMode(Mode.OFF);
            benchOff();
        } else if (group.equals("bench-d1")) {
            t50_staticMode(Mode.D1);
            benchD1();
        } else {
            throw new IllegalArgumentException(group);
        }
        System.out.println("== RESULT group=" + group + " pass=" + pass + " fail=" + fail);
        for (String f : failures) System.out.println("   FAILED: " + f);
        System.exit(fail == 0 ? 0 : 1);
    }

    // ------------------------------------------------------------------ helpers

    static void check(boolean cond, String what) {
        if (cond) { pass++; } else { fail++; failures.add(what); System.out.println("  FAIL " + what); }
    }

    static void eq(long expected, long actual, String what) {
        check(expected == actual, what + " (expected " + expected + ", got " + actual + ")");
    }

    static void section(String name) { System.out.println("-- " + name); }

    static Ledger ledger(Mode m, long budget) { return ledger(m, budget, true); }

    static Ledger ledger(Mode m, long budget, boolean reaper) {
        Config c = Config.forTest(m, budget);
        c.startReaper = reaper;
        c.disableExplicitGc = Boolean.FALSE;
        return new Ledger(c);
    }

    static int siteSeq;
    static Site site(String fam, Site.Role... roles) { return Site.of("t" + (siteSeq++) + "." + fam, fam, roles); }

    static LedgerFullException expectFull(Runnable r) {
        try { r.run(); } catch (LedgerFullException e) { return e; }
        return null;
    }

    static void gcUntil(Cond c, long timeoutMs) throws InterruptedException {
        long end = System.currentTimeMillis() + timeoutMs;
        while (!c.ok() && System.currentTimeMillis() < end) { System.gc(); Thread.sleep(20); }
    }

    interface Cond { boolean ok(); }

    static String gcNames() {
        StringBuilder b = new StringBuilder();
        for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) b.append(g.getName()).append('|');
        return b.toString();
    }

    static List<String> readLines(File f) throws Exception {
        List<String> l = new ArrayList<String>();
        BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8));
        try { String s; while ((s = r.readLine()) != null) l.add(s); } finally { r.close(); }
        return l;
    }

    /** Invariants every quiescent ledger must satisfy. */
    static void invariantsQuiescent(Ledger l, String tag) {
        Snapshot s = l.snapshot();
        long siteSum = 0;
        for (Long v : s.siteHeld.values()) siteSum += v;
        long ownerSum = 0;
        for (Owner o : l.owners.values()) ownerSum += o.held();
        eq(s.used, siteSum, tag + ": used == sum(site held)");
        eq(s.used, ownerSum, tag + ": used == sum(owner held)");
        if (l.mode.perFamily()) {
            long fam = 0;
            for (Ledger.FamilyState f : l.families.values()) fam += f.held.get();
            eq(s.used, fam, tag + ": used == sum(family held)");
        }
    }

    // ------------------------------------------------------------------ tests

    static void t01_modesAndRoles() {
        section("t01 modes and roles (§2.1 table)");
        Site simple = Site.of("t01.simple", "C", Site.Role.SIMPLE);
        Site plus = Site.of("t01.plus", "C", Site.Role.SIMPLE_PLUS);
        Site br = Site.of("t01.breaker", "C", Site.Role.BREAKER);
        Site thr = Site.of("t01.thrower", "C", Site.Role.THROWER);
        Site d1 = Site.of("t01.d1", "C", Site.Role.D1);
        Object[][] expect = {
            {Mode.OFF, false, false, false, false, false},
            {Mode.SIMPLE, true, false, false, false, false},
            {Mode.SIMPLE_PLUS, false, true, false, false, false},
            {Mode.BREAKER, false, false, true, false, false},
            {Mode.THROWER, false, false, false, true, false},
            {Mode.PERSITE, false, false, false, false, true},
            {Mode.PARTITION, false, false, false, false, true},
            {Mode.D1, true, false, false, false, true},
            {Mode.D1_NOGC, true, false, false, false, true},
            {Mode.D14, true, false, false, false, true},
        };
        Site[] ss = {simple, plus, br, thr, d1};
        for (Object[] row : expect) {
            Mode m = (Mode) row[0];
            Ledger l = ledger(m, 10 * MiB, false);
            for (int i = 0; i < ss.length; i++)
                check(l.enabled(ss[i]) == (Boolean) row[i + 1], "mode " + m + " uses " + ss[i] + " == " + row[i + 1]);
            l.shutdown();
        }
        check(Mode.parse("SIMPLE+") == Mode.SIMPLE_PLUS, "parse SIMPLE+");
        check(Mode.parse("D1+4") == Mode.D14, "parse D1+4");
        check(Mode.parse(null) == Mode.OFF, "parse default OFF");
        try { Site.of("t01.d1", "C", Site.Role.SIMPLE); check(false, "redefine site must fail"); }
        catch (IllegalArgumentException e) { check(true, "redefine site fails"); }
        check(Site.of("t01.d1", "C", Site.Role.D1) == d1, "same definition returns the same site");
    }

    static void t02_accountingAndIdempotence() {
        section("t02 charge/release accounting and idempotence");
        final Ledger l = ledger(Mode.D1, 10 * MiB, false);
        final Site s = site("A", Site.Role.D1);
        Site s2 = site("A", Site.Role.SIMPLE);
        Site plusOnly = site("A", Site.Role.SIMPLE_PLUS);
        final Owner a = l.owner(Owner.Kind.CONN, "a");
        Charge c = l.charge(s, a, 1000, null, false);
        eq(1000, l.used.get(), "used after charge");
        eq(1000, a.held(), "owner held");
        eq(1000, l.state(s).held.sum(), "site held");
        l.grow(c, 500, false);
        eq(1500, c.bytes(), "grow +500");
        l.grow(c, -200, false);
        eq(1300, c.bytes(), "grow -200 (partial release)");
        eq(1300, l.used.get(), "used after grow");
        l.release(c);
        eq(0, l.used.get(), "used after release");
        l.release(c);
        l.release(c);
        eq(0, l.used.get(), "release idempotent (3 calls)");
        eq(0, a.held(), "owner held idempotent");
        check(c.isReleased(), "isReleased");
        l.grow(c, 100, false);
        eq(0, l.used.get(), "grow on a released charge is a no-op");
        Charge simple = l.charge(s2, a, 300, null, false);
        eq(300, l.used.get(), "D1 also charges SIMPLE points");
        l.release(simple);
        check(l.charge(plusOnly, a, 300, null, false).isNoop(), "SIMPLE_PLUS point is NOOP in D1");
        Charge n = Charge.NOOP;
        l.release(n); l.grow(n, 5, true); l.transfer(n, a);
        eq(0, l.used.get(), "NOOP operations have no effect");
        // full: refused charge leaves the counters unchanged
        final Charge big = l.charge(s, a, 9 * MiB, null, false);
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s, a, 2 * MiB, null, false); } });
        check(e != null, "over-budget charge throws LedgerFullException");
        if (e != null) {
            eq(2 * MiB, e.bytes, "exception bytes");
            eq(9 * MiB, e.used, "exception used");
            eq(10 * MiB, e.budget, "exception budget");
            check(e.owner.equals("CONN:a") && e.site.equals(s.name) && e.mode == Mode.D1, "exception site/owner/mode");
        }
        eq(9 * MiB, l.used.get(), "refused charge not counted");
        e = expectFull(new Runnable() { public void run() { l.grow(big, 2 * MiB, false); } });
        check(e != null, "over-budget grow throws");
        eq(9 * MiB, big.bytes(), "refused grow leaves the charge unchanged");
        eq(2, l.refusals.sum(), "refusals counted");
        Charge exact = l.charge(s, a, MiB, null, false);
        eq(10 * MiB, l.used.get(), "charge to exactly B is admitted (<= B)");
        l.release(exact); l.release(big);
        eq(0, l.used.get(), "all released");
        eq(0, l.liveCharges.sum(), "live charges 0");
        try { l.charge(s, a, -1, null, false); check(false, "negative charge must fail"); }
        catch (IllegalArgumentException x) { check(true, "negative charge rejected"); }
        invariantsQuiescent(l, "t02");
        l.shutdown();
    }

    static void t03_scopesAndOwners() {
        section("t03 scopes, owner attribution and owner removal");
        Ledger l = ledger(Mode.D1, 10 * MiB, false);
        Site s = site("A", Site.Role.D1);
        Owner a = l.owner(Owner.Kind.CONN, "conn 1");
        check(Ledger.currentOwner() == null, "no scope -> currentOwner null");
        Charge c;
        Scope sc = l.scope(a);
        try {
            check(Ledger.currentOwner() == a, "scope sets currentOwner");
            Owner b = l.owner(Owner.Kind.CONTAINER, "c1");
            Scope inner = l.scope(b);
            check(Ledger.currentOwner() == b, "nested scope");
            inner.close();
            check(Ledger.currentOwner() == a, "nested scope restores");
            c = l.charge(s, null, 4096, null, false);
        } finally { sc.close(); }
        check(Ledger.currentOwner() == null, "scope close restores null");
        check(c.owner() == a, "owner null -> current scope owner");
        eq(4096, a.held(), "held attributed to the scope owner");
        check(a.key.equals("CONN:conn_1"), "owner key cleaned of whitespace");
        Charge u = l.charge(s, null, 10, null, false);
        check(u.owner().key.equals("OTHER:unattributed"), "outside a scope -> OTHER:unattributed");
        l.release(u);
        check(l.owner(Owner.Kind.CONN, "conn 1") == a, "same (kind,id) returns the open owner");
        a.close();
        check(l.owners.containsKey("CONN:conn_1"), "closed owner holding bytes is kept");
        check(l.owner(Owner.Kind.CONN, "conn 1") != a, "closed owner is replaced by a new one for the same id");
        l.release(c);
        check(l.owners.get("CONN:conn_1") != a, "closed owner removed once it holds nothing");
        Owner e = l.owner(Owner.Kind.JOB, "j1");
        e.close();
        check(!l.owners.containsKey("JOB:j1"), "closed empty owner removed at close");
        check(l.systemOwner().kind == Owner.Kind.SYSTEM && l.owner(Owner.Kind.SYSTEM, "x") == l.systemOwner(), "SYSTEM owner");
        l.shutdown();
    }

    static void t04_phantomRelease() throws Exception {
        section("t04 phantom fallback release after GC (reaper thread)");
        final Ledger l = ledger(Mode.D1, 64 * MiB, true);
        Site s = site("P", Site.Role.D1);
        Owner a = l.owner(Owner.Kind.CONN, "p");
        byte[] holder = new byte[(int) MiB];
        long sz = Sizes.array(holder.length);
        Charge c = l.charge(s, a, sz, holder, true);
        check(c.hasPhantom(), "holder >= 64 KiB gets a phantom ref");
        eq(sz, l.phantomBytes.get(), "phantom-tracked bytes");
        holder = null;
        gcUntil(new Cond() { public boolean ok() { return l.used.get() == 0; } }, 10000);
        eq(0, l.used.get(), "unreleased dead holder released by the reaper after GC");
        eq(sz, l.reaperReleased.sum(), "reaper-released bytes counted");
        check(c.isReleased(), "charge marked released");
        eq(0, l.refs.size(), "ref set empty");
        eq(0, l.phantomBytes.get(), "phantom bytes 0");
        // explicit release clears the ref; a later GC releases nothing more
        byte[] h2 = new byte[(int) (128 * KiB)];
        Charge c2 = l.charge(s, a, Sizes.array(h2.length), h2, true);
        l.release(c2);
        eq(0, l.refs.size(), "explicit release removes the ref");
        h2 = null;
        System.gc(); Thread.sleep(200);
        eq(sz, l.reaperReleased.sum(), "no double release after explicit release");
        // small holders get no phantom ref (§2.2)
        byte[] small = new byte[1000];
        Charge c3 = l.charge(s, a, Sizes.array(1000), small, true);
        check(!c3.hasPhantom(), "holder < 64 KiB gets no phantom ref");
        l.release(c3);
        // pooled (holder null) -> no phantom
        Charge c4 = l.charge(s, a, 2 * MiB, null, true);
        check(!c4.hasPhantom(), "null holder (pooled) gets no phantom ref");
        l.release(c4);
        // a live holder is not released
        byte[] live = new byte[(int) MiB];
        keep = live;
        Charge c5 = l.charge(s, a, Sizes.array(live.length), live, true);
        live = null;
        for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(50); }
        check(!c5.isReleased(), "strongly reachable holder is not released by GC");
        keep = null;
        gcUntil(new Cond() { public boolean ok() { return l.used.get() == 0; } }, 10000);
        check(c5.isReleased(), "released after it became unreachable");
        invariantsQuiescent(l, "t04");
        l.shutdown();
    }

    static void t05_whenFullDrain() throws Exception {
        section("t05 when-full step 1: drain the reference queue (no reaper)");
        final Ledger l = ledger(Mode.D1, 4 * MiB, false);
        final Site s = site("W", Site.Role.D1);
        final Owner a = l.owner(Owner.Kind.CONN, "w");
        byte[] h = new byte[(int) (3 * MiB)];
        l.charge(s, a, Sizes.array(h.length), h, true);
        h = null;
        gcUntil(new Cond() { public boolean ok() { for (Ledger.PhantomCharge r : l.refs) if (r.isEnqueued()) return true; return false; } }, 10000);
        eq(1, l.reaperBacklog(), "dead holder enqueued, not yet processed (reaper backlog 1)");
        Charge c = l.charge(s, a, 2 * MiB, null, false);   // mayBlock=false: no GC assist possible
        check(!c.isNoop(), "charge admitted after the drain");
        eq(Sizes.array(3 * MiB), l.reaperReleased.sum(), "drain released the dead holder's bytes");
        eq(0, l.gcRequests.get(), "no GC requested");
        eq(0, l.reclaims.get(), "no reclaimer involved");
        l.release(c);
        invariantsQuiescent(l, "t05");
        l.shutdown();
    }

    static void t06_whenFullReclaimer() {
        section("t06 when-full step 2: site reclaimer, run once, retry");
        final Ledger l = ledger(Mode.D1, 4 * MiB, false);
        final Site s = site("R", Site.Role.D1);
        final Owner a = l.owner(Owner.Kind.JOB, "j");
        final ConcurrentLinkedQueue<Charge> fifo = new ConcurrentLinkedQueue<Charge>();
        for (int i = 0; i < 4; i++) fifo.add(l.charge(s, a, MiB, null, false));
        final AtomicInteger calls = new AtomicInteger();
        // H-B8-style: evict FIFO until the requested bytes fit
        l.registerReclaimer(s, new Reclaimer() {
            public long reclaim(Site site, long need) {
                calls.incrementAndGet();
                long freed = 0;
                Charge c;
                while (l.headroom(site) < need && (c = fifo.poll()) != null) { freed += c.bytes(); l.release(c); }
                return freed;
            }
        });
        Charge c = l.charge(s, a, (long) (2.5 * MiB), null, false);
        check(!c.isNoop(), "admitted after the reclaimer evicted");
        eq(1, calls.get(), "reclaimer ran once");
        eq(3 * MiB, l.reclaimedBytes.get(), "evicted until the request fits (3 x 1 MiB FIFO)");
        eq(1, fifo.size(), "one entry left");
        // a reclaimer that frees nothing: called once per when-full event, then refused
        final Site s2 = site("R2", Site.Role.D1);
        final AtomicInteger calls2 = new AtomicInteger();
        l.registerReclaimer(s2, new Reclaimer() { public long reclaim(Site site, long need) { calls2.incrementAndGet(); return 0; } });
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s2, a, 2 * MiB, null, true); } });
        check(e != null, "refused when the reclaimer frees nothing");
        eq(1, calls2.get(), "reclaimer called exactly once for the event");
        eq(0, l.gcRequests.get(), "no GC: no phantom-tracked bytes");
        l.release(c);
        for (Charge x : fifo) l.release(x);
        invariantsQuiescent(l, "t06");
        l.shutdown();
    }

    static void t07_whenFullGatedGcAndBoundedWait() throws Exception {
        section("t07 when-full step 3: gated System.gc() on a18-ledger-gc, bounded wait <= 511 ms, rate limit 2 s");
        final Ledger l = ledger(Mode.D1, 4 * MiB, false);
        final Site s = site("G", Site.Role.D1);
        final Owner a = l.owner(Owner.Kind.CONN, "g");
        byte[] h = new byte[(int) (3 * MiB)];
        l.charge(s, a, Sizes.array(h.length), h, true);
        h = null;                                           // dead, but no GC has run yet
        long t0 = System.nanoTime();
        Charge c = l.charge(s, a, 2 * MiB, null, true);
        long ms = (System.nanoTime() - t0) / 1000000;
        check(!c.isNoop(), "admitted after the GC assist freed the dead holder");
        eq(1, l.gcRequests.get(), "one GC requested");
        Thread.sleep(200);
        eq(1, l.gcAssists.get(), "one System.gc() run by the gc thread");
        check(ms <= 600, "admitted within the bounded wait (" + ms + " ms)");
        boolean gcThreadSeen = false;
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("a18-ledger-gc")) gcThreadSeen = true;
        check(gcThreadSeen, "System.gc() runs on the dedicated a18-ledger-gc thread");
        l.release(c);
        // within 2 s: gate passes (live phantom bytes) but no new GC; bounded wait, then refuse
        byte[] live = new byte[(int) (3 * MiB)];
        keep = live;
        final Charge lc = l.charge(s, a, Sizes.array(live.length), live, true);
        t0 = System.nanoTime();
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s, a, 2 * MiB, null, true); } });
        ms = (System.nanoTime() - t0) / 1000000;
        check(e != null, "refused when GC frees nothing");
        eq(1, l.gcRequests.get(), "rate limit: no second System.gc() within 2 s");
        check(ms >= 500 && ms < 1000, "bounded wait 1+2+...+256 = 511 ms before the refusal (" + ms + " ms)");
        // after 2 s: a new GC is allowed
        Thread.sleep(2100);
        e = expectFull(new Runnable() { public void run() { l.charge(s, a, 2 * MiB, null, true); } });
        check(e != null, "still refused: the holder is live");
        eq(2, l.gcRequests.get(), "a second GC after the 2 s interval");
        keep = null;
        l.release(lc);
        invariantsQuiescent(l, "t07");
        l.shutdown();
    }

    static void t08_whenFullGateClosed() throws Exception {
        section("t08 GC gate closed: phantom bytes < request; mayBlock=false; D1_NOGC");
        final Ledger l = ledger(Mode.D1, 4 * MiB, false);
        final Site s = site("N", Site.Role.D1);
        final Owner a = l.owner(Owner.Kind.CONN, "n");
        byte[] h = new byte[(int) MiB];
        l.charge(s, a, Sizes.array(h.length), h, true);
        h = null;
        final Charge fill = l.charge(s, a, 2 * MiB + 512 * KiB, null, true);
        long t0 = System.nanoTime();
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s, a, 2 * MiB, null, true); } });
        long ms = (System.nanoTime() - t0) / 1000000;
        check(e != null, "refused");
        eq(0, l.gcRequests.get(), "no GC: phantom-tracked bytes (1 MiB) < request (2 MiB)");
        check(ms < 100, "refused without the bounded wait (" + ms + " ms)");
        l.release(fill);
        // mayBlock = false with enough dead phantom bytes: no GC
        final Ledger l2 = ledger(Mode.D1, 4 * MiB, false);
        byte[] h2 = new byte[(int) (3 * MiB)];
        l2.charge(s, a, Sizes.array(h2.length), h2, true);
        h2 = null;
        e = expectFull(new Runnable() { public void run() { l2.charge(s, l2.owner(Owner.Kind.CONN, "n"), 2 * MiB, null, false); } });
        check(e != null || l2.reaperReleased.sum() > 0, "mayBlock=false: refused unless a natural GC already enqueued it");
        eq(0, l2.gcRequests.get(), "mayBlock=false: no GC requested");
        // D1_NOGC: same scenario, mayBlock = true
        final Ledger l3 = ledger(Mode.D1_NOGC, 4 * MiB, false);
        byte[] h3 = new byte[(int) (3 * MiB)];
        l3.charge(s, l3.owner(Owner.Kind.CONN, "n"), Sizes.array(h3.length), h3, true);
        h3 = null;
        expectFull(new Runnable() { public void run() { l3.charge(s, l3.owner(Owner.Kind.CONN, "n"), 2 * MiB, null, true); } });
        eq(0, l3.gcRequests.get(), "D1_NOGC: no GC requested");
        // explicit DisableExplicitGC override
        Config c = Config.forTest(Mode.D1, 4 * MiB); c.startReaper = false; c.disableExplicitGc = Boolean.TRUE;
        final Ledger l4 = new Ledger(c);
        byte[] h4 = new byte[(int) (3 * MiB)];
        l4.charge(s, l4.owner(Owner.Kind.CONN, "n"), Sizes.array(h4.length), h4, true);
        h4 = null;
        expectFull(new Runnable() { public void run() { l4.charge(s, l4.owner(Owner.Kind.CONN, "n"), 2 * MiB, null, true); } });
        eq(0, l4.gcRequests.get(), "DisableExplicitGC (override true): no GC requested");
        check(!new Ledger(Config.forTest(Mode.OFF, 1)).disableExplicitGc || "true".equals(Config.vmOption("DisableExplicitGC")),
                "DisableExplicitGC detection matches the VM flag");
        l.shutdown(); l2.shutdown(); l3.shutdown(); l4.shutdown();
    }

    static void t09_refusalLogAndCsv() throws Exception {
        section("t09 refusal line format, ledger.csv fields, recount log");
        File dir = new File(tmpRoot, "t09");
        Config c = Config.forTest(Mode.D1, 4 * MiB);
        c.outDir = dir.getPath(); c.csvPeriodMs = 100; c.startReaper = false; c.disableExplicitGc = Boolean.FALSE;
        final Ledger l = new Ledger(c);
        final Site s = site("L", Site.Role.D1);
        final Owner a = l.owner(Owner.Kind.CONN, "10.0.0.1:5000");
        final Charge big = l.charge(s, a, 3 * MiB, null, false);
        expectFull(new Runnable() { public void run() { l.charge(s, a, 2 * MiB, null, false); } });
        long diff = l.recount(s, new LongSupplier() { public long getAsLong() { return 3 * MiB - 100; } });
        eq(100, diff, "recount returns held - recount");
        Thread.sleep(350);
        l.shutdown();
        List<String> log = readLines(new File(dir, "ledger.log"));
        String refusal = null;
        for (String x : log) if (x.endsWith(" REFUSE")) refusal = x;
        check(refusal != null, "a REFUSE line in ledger.log");
        if (refusal != null) {
            String[] f = refusal.split(" ");
            eq(8, f.length, "refusal line has 8 fields: epoch site owner bytes used budget mode action");
            check(f[0].matches("\\d{10}\\.\\d{3}"), "epoch seconds.millis: " + f[0]);
            check(f[1].equals(s.name), "site field");
            check(f[2].equals("CONN:10.0.0.1:5000"), "owner field");
            check(f[3].equals(String.valueOf(2 * MiB)) && f[4].equals(String.valueOf(3 * MiB))
                    && f[5].equals(String.valueOf(4 * MiB)) && f[6].equals("D1"), "bytes/used/budget/mode fields");
        }
        List<String> csv = readLines(new File(dir, "ledger.csv"));
        check(csv.size() >= 3, "ledger.csv has header + rows (" + csv.size() + " lines)");
        String[] hdr = csv.get(0).split(",");
        List<String> need = Arrays.asList("used", "budget", "site_held", "top5_owners", "refusals", "gc_assists",
                "assist_stw_ms", "reaper_released_bytes", "reaper_backlog", "ledger_footprint_bytes");
        check(Arrays.asList(hdr).containsAll(need), "csv header has the §2.1 fields");
        String[] row = csv.get(csv.size() - 1).split(",", -1);
        eq(hdr.length, row.length, "csv row column count");
        check(row[Arrays.asList(hdr).indexOf("used")].equals(String.valueOf(3 * MiB)), "csv used");
        check(row[Arrays.asList(hdr).indexOf("refusals")].equals("1"), "csv refusals");
        check(row[Arrays.asList(hdr).indexOf("top5_owners")].equals("CONN:10.0.0.1:5000=" + 3 * MiB), "csv top5 owners");
        check(Long.parseLong(row[Arrays.asList(hdr).indexOf("ledger_footprint_bytes")]) > 0, "csv footprint > 0");
        List<String> rc = readLines(new File(dir, "ledger-recount.log"));
        check(rc.size() == 1 && rc.get(0).endsWith(" " + (3 * MiB) + " " + (3 * MiB - 100) + " 100"), "recount line");
        l.release(big);
    }

    /** Hook-like control: pause/close/resume record their times; close releases the owner's charges. */
    static final class Ctl implements OwnerControl {
        final Ledger l; final List<Charge> charges = new ArrayList<Charge>();
        volatile long pausedAt, closedAt, resumedAt;
        final AtomicInteger pauses = new AtomicInteger(), closes = new AtomicInteger(), resumes = new AtomicInteger();
        Ctl(Ledger l) { this.l = l; }
        public void pause() { pausedAt = System.nanoTime(); pauses.incrementAndGet(); }
        public void resume() { resumedAt = System.nanoTime(); resumes.incrementAndGet(); }
        public void close() {
            closedAt = System.nanoTime(); closes.incrementAndGet();
            synchronized (charges) { for (Charge c : charges) l.release(c); charges.clear(); }
        }
        void add(Charge c) { synchronized (charges) { charges.add(c); } }
    }

    static void t10_d14PauseThenClose() throws Exception {
        section("t10 D14: pause the largest owner (ties -> oldest), close it after 5 s if still largest and full");
        final Ledger l = ledger(Mode.D14, 10 * MiB, false);
        final Site s = site("D", Site.Role.D1);
        Owner A = l.owner(Owner.Kind.CONN, "A");   // older
        Owner B = l.owner(Owner.Kind.CONN, "B");
        final Owner C = l.owner(Owner.Kind.CONN, "C");
        Ctl ca = new Ctl(l), cb = new Ctl(l);
        A.setControl(ca); B.setControl(cb);
        l.charge(s, l.systemOwner(), MiB, null, false);   // SYSTEM is never a victim even if largest-ish
        ca.add(l.charge(s, A, 2 * MiB, null, false));
        ca.add(l.charge(s, A, 2 * MiB, null, false));
        cb.add(l.charge(s, B, 4 * MiB, null, false));
        check(l.largest() == A, "tie at 4 MiB -> the oldest owner (A)");
        long t0 = System.nanoTime();
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s, C, 3 * MiB, null, true); } });
        check(e != null, "requester refused while full");
        eq(1, ca.pauses.get(), "A paused");
        eq(0, cb.pauses.get(), "B not paused");
        // keep the budget full: C keeps asking every 200 ms
        Charge got = null;
        while (System.nanoTime() - t0 < 7000L * 1000000 && got == null) {
            try { got = l.charge(s, C, 3 * MiB, null, true); } catch (LedgerFullException x) { Thread.sleep(200); }
        }
        eq(1, ca.closes.get(), "A closed");
        long pauseToClose = (ca.closedAt - ca.pausedAt) / 1000000;
        check(pauseToClose >= 5000 && pauseToClose < 5500, "close 5 s after the pause (" + pauseToClose + " ms)");
        check(got != null, "after the close the requester is admitted");
        eq(0, A.held(), "closing A released its charges");
        eq(0, cb.pauses.get() + cb.closes.get(), "no further victim (B untouched)");
        eq(2, l.victimActions.get(), "two victim actions (pause, close)");
        invariantsQuiescentAfter(l, "t10");
        l.shutdown();
    }

    static void invariantsQuiescentAfter(Ledger l, String tag) { invariantsQuiescent(l, tag); }

    static void t11_d14ResumeAndTiesAndRateLimit() throws Exception {
        section("t11 D14: resume when no longer full / not largest; close-at-once fallback with the 100 ms limit");
        // (a) no longer full: no refusals in the window before the 5 s check -> resume
        Config cf = Config.forTest(Mode.D14, 10 * MiB); cf.startReaper = false; cf.d14PauseMs = 1000; cf.d14FullWindowMs = 300; cf.disableExplicitGc = false;
        final Ledger l = new Ledger(cf);
        final Site s = site("D", Site.Role.D1);
        Owner A = l.owner(Owner.Kind.CONN, "A");
        final Owner C = l.owner(Owner.Kind.CONN, "C");
        Ctl ca = new Ctl(l); A.setControl(ca);
        ca.add(l.charge(s, A, 8 * MiB, null, false));
        expectFull(new Runnable() { public void run() { l.charge(s, C, 3 * MiB, null, false); } });
        eq(1, ca.pauses.get(), "(a) A paused");
        Thread.sleep(1300);
        eq(0, ca.closes.get(), "(a) A not closed: no refusal within the full window at the check");
        eq(1, ca.resumes.get(), "(a) A resumed");
        l.shutdown();
        // (b) still full but no longer the largest -> resume
        final Ledger l2 = new Ledger(cf);
        Owner A2 = l2.owner(Owner.Kind.CONN, "A");
        Owner B2 = l2.owner(Owner.Kind.CONN, "B");
        final Owner C2 = l2.owner(Owner.Kind.CONN, "C");
        Ctl ca2 = new Ctl(l2), cb2 = new Ctl(l2); A2.setControl(ca2); B2.setControl(cb2);
        Charge a1 = l2.charge(s, A2, 5 * MiB, null, false);
        cb2.add(l2.charge(s, B2, 4 * MiB, null, false));
        expectFull(new Runnable() { public void run() { l2.charge(s, C2, 3 * MiB, null, false); } });
        eq(1, ca2.pauses.get(), "(b) A paused");
        l2.grow(a1, -2 * MiB, false);        // A shrinks to 3 MiB: B (4 MiB) is now largest
        long end = System.currentTimeMillis() + 1300;
        while (System.currentTimeMillis() < end) {
            expectFull(new Runnable() { public void run() { l2.charge(s, C2, 4 * MiB, null, false); } });
            Thread.sleep(100);
        }
        eq(0, ca2.closes.get(), "(b) A not closed: no longer the largest");
        eq(1, ca2.resumes.get(), "(b) A resumed");
        check(cb2.pauses.get() >= 1, "(b) the next refusal pauses the new largest (B)");
        l2.release(a1);
        l2.shutdown();
        // (c) frozen fallback: close at once; at most one victim action per 100 ms
        Config cc = Config.forTest(Mode.D14, 10 * MiB); cc.startReaper = false; cc.d14CloseAtOnce = true; cc.disableExplicitGc = false;
        final Ledger l3 = new Ledger(cc);
        Owner[] os = new Owner[3]; Ctl[] cs = new Ctl[3];
        for (int i = 0; i < 3; i++) {
            os[i] = l3.owner(Owner.Kind.CONN, "o" + i); cs[i] = new Ctl(l3); os[i].setControl(cs[i]);
            cs[i].add(l3.charge(s, os[i], 3 * MiB, null, false));
        }
        final Owner req = l3.owner(Owner.Kind.CONN, "req");
        expectFull(new Runnable() { public void run() { l3.charge(s, req, 2 * MiB, null, false); } });
        eq(1, cs[0].closes.get(), "(c) close at once: the oldest of the tied largest closed");
        cs[1].add(l3.charge(s, os[1], 2 * MiB, null, false));  // refill: o1 = 5 MiB
        expectFull(new Runnable() { public void run() { l3.charge(s, req, 2 * MiB, null, false); } });
        eq(0, cs[1].closes.get(), "(c) second refusal within 100 ms takes no victim action");
        Thread.sleep(120);
        expectFull(new Runnable() { public void run() { l3.charge(s, req, 2 * MiB, null, false); } });
        eq(1, cs[1].closes.get(), "(c) after 100 ms the next refusal closes the new largest");
        l3.shutdown();
    }

    static void t12_persitePartitionVsD1() {
        section("t12 PERSITE (B per family, no sum) and PARTITION (B/2 per family) vs D1 (one sum)");
        final long B = 10 * MiB;
        final Site sa = Site.of("t12.a", "FA", Site.Role.D1);
        final Site sb = Site.of("t12.b", "FB", Site.Role.D1);
        // D1: combined refused, each alone admitted
        final Ledger d1 = ledger(Mode.D1, B, false);
        final Owner o = d1.owner(Owner.Kind.CONN, "x");
        Charge a = d1.charge(sa, o, 6 * MiB, null, false);
        check(expectFull(new Runnable() { public void run() { d1.charge(sb, o, 6 * MiB, null, false); } }) != null,
                "D1: second component refused (sum 12 MiB > B)");
        d1.release(a);
        Charge b = d1.charge(sb, o, 6 * MiB, null, false);
        check(!b.isNoop(), "D1: component alone (6 MiB > B/2) admitted");
        d1.release(b);
        d1.shutdown();
        // PERSITE: both admitted (sum 1.2 B), cap B per family
        final Ledger ps = ledger(Mode.PERSITE, B, false);
        final Owner po = ps.owner(Owner.Kind.CONN, "x");
        Charge pa = ps.charge(sa, po, 6 * MiB, null, false);
        Charge pb = ps.charge(sb, po, 6 * MiB, null, false);
        eq(12 * MiB, ps.used.get(), "PERSITE: both admitted, sum 12 MiB > B (no sum)");
        LedgerFullException e = expectFull(new Runnable() { public void run() { ps.charge(sa, po, 5 * MiB, null, false); } });
        check(e != null, "PERSITE: family FA over B refused");
        if (e != null) { eq(6 * MiB, e.used, "PERSITE refusal reports the family counter"); eq(B, e.budget, "PERSITE cap = B"); }
        eq(4 * MiB, ps.headroom(sa), "PERSITE headroom per family");
        invariantsQuiescent(ps, "t12 PERSITE");
        ps.release(pa); ps.release(pb);
        ps.shutdown();
        // PARTITION: each family capped at B/2
        final Ledger pt = ledger(Mode.PARTITION, B, false);
        final Owner to = pt.owner(Owner.Kind.CONN, "x");
        e = expectFull(new Runnable() { public void run() { pt.charge(sa, to, 6 * MiB, null, false); } });
        check(e != null, "PARTITION: component alone above B/2 refused (over-refusal)");
        if (e != null) eq(B / 2, e.budget, "PARTITION cap = B/2");
        Charge t1 = pt.charge(sa, to, 4 * MiB, null, false);
        Charge t2 = pt.charge(sb, to, 4 * MiB, null, false);
        check(expectFull(new Runnable() { public void run() { pt.charge(sb, to, 2 * MiB, null, false); } }) != null,
                "PARTITION: family FB over B/2 refused");
        eq(8 * MiB, pt.used.get(), "PARTITION: the two families sum to <= B");
        // site reclaimers still run in PARTITION
        final AtomicInteger rc = new AtomicInteger();
        final Charge[] victim = {t1};
        pt.registerReclaimer(sa, new Reclaimer() { public long reclaim(Site s, long need) {
            rc.incrementAndGet(); long b0 = victim[0].bytes(); pt.release(victim[0]); return b0; } });
        Charge t3 = pt.charge(sa, to, 3 * MiB, null, false);
        check(!t3.isNoop() && rc.get() == 1, "PARTITION: the site reclaimer ran and the charge was admitted");
        invariantsQuiescent(pt, "t12 PARTITION");
        pt.release(t2); pt.release(t3);
        eq(0, pt.used.get(), "PARTITION: all released");
        pt.shutdown();
    }

    static void t13_externalsInSum() {
        section("t13 flush-only pool counters in the sum (single-sum modes only)");
        final AtomicLong memstore = new AtomicLong(5 * MiB);
        LongSupplier sup = new LongSupplier() { public long getAsLong() { return memstore.get(); } };
        final Site s = site("X", Site.Role.D1);
        final Ledger d1 = ledger(Mode.D1, 10 * MiB, false);
        d1.registerExternal("memstore", sup);
        final Owner o = d1.owner(Owner.Kind.USER_TABLE, "t");
        check(expectFull(new Runnable() { public void run() { d1.charge(s, o, 6 * MiB, null, false); } }) != null,
                "D1: 5 MiB pool + 6 MiB refused");
        memstore.set(MiB);   // flushed
        Charge c = d1.charge(s, o, 6 * MiB, null, false);
        check(!c.isNoop(), "D1: admitted after the pool counter dropped");
        eq(MiB, d1.snapshot().external, "snapshot external");
        eq(3 * MiB, d1.headroom(s), "headroom includes externals");
        d1.release(c);
        d1.shutdown();
        final Ledger ps = ledger(Mode.PERSITE, 10 * MiB, false);
        ps.registerExternal("memstore", sup);
        memstore.set(9 * MiB);
        Charge p = ps.charge(s, ps.owner(Owner.Kind.USER_TABLE, "t"), 6 * MiB, null, false);
        check(!p.isNoop(), "PERSITE: pool counters are not part of the per-site caps");
        ps.release(p);
        ps.shutdown();
    }

    static void t14_transferPooledChunk() {
        section("t14 transfer: HB-S8 pooled chunk SYSTEM <-> region owner (net zero)");
        final Ledger l = ledger(Mode.D1, 10 * MiB, false);
        final Site chunk = site("HB-S8", Site.Role.D1);
        Owner sys = l.systemOwner();
        final Owner region = l.owner(Owner.Kind.USER_TABLE, "usertable,r1");
        long cs = Sizes.array(2 * MiB);
        Charge c = l.charge(chunk, sys, cs, null, false);   // fresh chunk allocated into the pool: a new charge
        check(!c.hasPhantom(), "pooled chunk: no phantom ref");
        l.transfer(c, region);                              // getChunk() takes a pooled chunk
        eq(cs, l.used.get(), "transfer is net zero on used");
        eq(0, sys.held(), "SYSTEM held after transfer out");
        eq(cs, region.held(), "region held after transfer in");
        check(c.owner() == region, "charge owner updated");
        // fill to (near) full, transfer back still works (needs no free budget)
        final Charge fill = l.charge(chunk, region, 10 * MiB - cs, null, false);
        check(expectFull(new Runnable() { public void run() { l.charge(chunk, region, 1, null, false); } }) != null, "budget full");
        l.transfer(c, sys);                                 // putbackChunks
        eq(10 * MiB, l.used.get(), "pooled chunk stays charged after putback");
        eq(cs, sys.held(), "SYSTEM holds the pooled chunk");
        l.transfer(c, region);
        eq(10 * MiB, l.used.get(), "re-take from the pool when full: transfer, not refused");
        l.transfer(c, sys);
        l.release(fill);
        region.close();
        check(!l.owners.containsKey(region.key), "region owner removed once closed and empty");
        check(l.largest() == null, "SYSTEM is never a D14 victim (largest() ignores it)");
        l.release(c);
        l.transfer(c, region);
        eq(0, region.held(), "transfer of a released charge is a no-op");
        invariantsQuiescent(l, "t14");
        l.shutdown();
    }

    static void t15_batch() throws Exception {
        section("t15 Batch: 256 KiB quantum, reserve-ahead, one phantom on the request holder");
        final Ledger l = ledger(Mode.D1, 1 * MiB, true);
        Site s = site("U3", Site.Role.D1);
        Owner o = l.owner(Owner.Kind.CONN, "r");
        Object request = new Object();
        Batch b = l.batch(s, o, Batch.DEFAULT_QUANTUM, request, true);
        b.add(150);
        eq(256 * KiB, l.used.get(), "first add reserves one quantum");
        check(b.charge().hasPhantom(), "batch charge has the request's phantom ref");
        for (int i = 0; i < 2000; i++) b.add(150);
        eq(2001 * 150, b.added(), "added bytes");
        eq(512 * KiB, l.used.get(), "rounded up to whole quanta");
        check(l.used.get() - b.added() < Batch.DEFAULT_QUANTUM, "slack < quantum");
        Batch b2 = l.batch(s, o, Batch.DEFAULT_QUANTUM);
        b2.add(512 * KiB);
        final Batch fb = b2;
        LedgerFullException e = expectFull(new Runnable() { public void run() { fb.add(1); } });
        check(e != null, "batch add refused when the next quantum does not fit");
        eq(512 * KiB, b2.added(), "refused add undone");
        b2.close();
        b.close();
        eq(0, l.used.get(), "close releases the batch");
        Batch b3 = l.batch(s, o, Batch.DEFAULT_QUANTUM, new Object(), true);
        b3.add(10);
        b3 = null;
        gcUntil(new Cond() { public boolean ok() { return l.used.get() == 0; } }, 10000);
        eq(0, l.used.get(), "abandoned batch released by the phantom on its holder");
        Site off = site("U3", Site.Role.SIMPLE_PLUS);
        Batch b4 = l.batch(off, o, Batch.DEFAULT_QUANTUM);
        b4.add(1000);
        check(b4.charge() == null && l.used.get() == 0, "batch on a site the mode does not use is inert");
        keep = request; keep = null;
        l.shutdown();
    }

    static void t16_thrower() throws Exception {
        section("t16 THROWER: explicit release ignored; release by phantom fallback only");
        final Ledger l = ledger(Mode.THROWER, 64 * MiB, true);
        Site s = site("T", Site.Role.THROWER);
        Site d1 = site("T", Site.Role.D1);
        Owner o = l.owner(Owner.Kind.CONN, "t");
        check(l.charge(d1, o, 100, null, false).isNoop(), "D1 site NOOP in THROWER");
        byte[] h = new byte[(int) MiB];
        Charge c = l.charge(s, o, Sizes.array(h.length), h, true);
        l.release(c);
        eq(Sizes.array(MiB), l.used.get(), "explicit release ignored");
        eq(1, l.explicitIgnored.sum(), "ignored release counted");
        h = null;
        gcUntil(new Cond() { public boolean ok() { return l.used.get() == 0; } }, 10000);
        eq(0, l.used.get(), "released by the phantom fallback");
        eq(Sizes.array(MiB), l.reaperReleased.sum(), "reaper-released bytes > 0 (fallback exercised)");
        l.shutdown();
    }

    static void t17_sizes() {
        section("t17 Sizes helper");
        eq(16, Sizes.array(0), "array(0)");
        eq(24, Sizes.array(1), "array(1)");
        eq(24, Sizes.array(8), "array(8)");
        eq(32, Sizes.array(9), "array(9)");
        eq(2097168, Sizes.array(2097152), "array(2 MiB) (HB-S8 OnheapChunk)");
        eq(8016, Sizes.charArray(4000), "charArray(4000) (H-B8 4,000-char key)");
        eq(24, Sizes.shell(8), "shell(8): JDK 8 String shell");
        long r = 16 * MiB;
        eq(8 * MiB - 1, Sizes.g1Humongous(8 * MiB - 1, r), "g1Humongous below region/2: unchanged");
        eq(16 * MiB, Sizes.g1Humongous(8 * MiB, r), "g1Humongous at region/2: one region");
        eq(32 * MiB, Sizes.g1Humongous(16 * MiB + 1, r), "g1Humongous 16 MiB + 1: two regions");
        eq(Sizes.G1 ? Sizes.g1Humongous(Sizes.array(100 * MiB), Sizes.G1_REGION) : Sizes.array(100 * MiB),
                Sizes.g1Humongous(Sizes.array(100 * MiB)), "g1Humongous(n) rounds on G1 only");
        eq(2094, Sizes.FILESTATUS_ENTRY_R0A, "R0a FileStatus entry constant");
        System.out.println("  info: G1=" + Sizes.G1 + " region=" + Sizes.G1_REGION);
    }

    /** Many threads: charge / grow / shrink / transfer / batch / release / double release; invariant checks. */
    static void stress(final Ledger l, final Site[] sites, final long capPerCounter, String tag) throws Exception {
        final int threads = 32, ops = 20000;
        final Owner[] owners = new Owner[8];
        for (int i = 0; i < owners.length; i++) owners[i] = l.owner(Owner.Kind.CONN, "s" + i);
        final AtomicBoolean stop = new AtomicBoolean();
        final AtomicLong violations = new AtomicLong(), samples = new AtomicLong(), refused = new AtomicLong();
        final AtomicLong maxSeen = new AtomicLong();
        Thread monitor = new Thread(new Runnable() { public void run() {
            while (!stop.get()) {
                long u;
                if (l.mode.perFamily()) {
                    u = 0;
                    for (Ledger.FamilyState f : l.families.values()) u = Math.max(u, f.held.get());
                } else u = l.used.get();
                if (u > capPerCounter) violations.incrementAndGet();
                if (u > maxSeen.get()) maxSeen.set(u);
                samples.incrementAndGet();
            }
        }});
        monitor.start();
        final ConcurrentLinkedQueue<Charge> shared = new ConcurrentLinkedQueue<Charge>();
        final List<List<Charge>> leftovers = new ArrayList<List<Charge>>();
        final CountDownLatch start = new CountDownLatch(1), done = new CountDownLatch(threads);
        final List<Throwable> errors = new ArrayList<Throwable>();
        for (int t = 0; t < threads; t++) {
            final int tid = t;
            final List<Charge> mine = new ArrayList<Charge>();
            leftovers.add(mine);
            new Thread(new Runnable() { public void run() {
                Random r = new Random(tid);
                try {
                    start.await();
                    for (int i = 0; i < ops; i++) {
                        int op = r.nextInt(10);
                        Site s = sites[r.nextInt(sites.length)];
                        Owner o = owners[r.nextInt(owners.length)];
                        try {
                            if (op <= 3 || mine.isEmpty()) {
                                mine.add(l.charge(s, o, 1 + r.nextInt(256 * 1024), null, r.nextBoolean() && r.nextInt(50) == 0));
                            } else if (op == 4) {
                                l.grow(mine.get(r.nextInt(mine.size())), 1 + r.nextInt(64 * 1024), false);
                            } else if (op == 5) {
                                l.grow(mine.get(r.nextInt(mine.size())), -(1 + r.nextInt(64 * 1024)), false);
                            } else if (op == 6) {
                                l.transfer(mine.get(r.nextInt(mine.size())), r.nextInt(4) == 0 ? l.systemOwner() : o);
                            } else if (op == 7) {
                                Batch b = l.batch(s, o, 64 * 1024);
                                try { for (int k = 0; k < 20; k++) b.add(100 + r.nextInt(5000)); } finally { b.close(); }
                            } else if (op == 8) {
                                Charge c = mine.remove(r.nextInt(mine.size()));
                                shared.add(c);               // released by two threads concurrently below
                                l.release(c);
                            } else {
                                Charge c = shared.poll();
                                if (c != null) l.release(c); // second (concurrent) release of a shared charge
                                else l.release(mine.remove(r.nextInt(mine.size())));
                            }
                        } catch (LedgerFullException e) {
                            refused.incrementAndGet();
                            if (!mine.isEmpty()) l.release(mine.remove(r.nextInt(mine.size())));
                        }
                    }
                } catch (Throwable e) { synchronized (errors) { errors.add(e); } }
                finally { done.countDown(); }
            }}, "stress-" + t).start();
        }
        long t0 = System.nanoTime();
        start.countDown();
        done.await();
        long ms = (System.nanoTime() - t0) / 1000000;
        stop.set(true);
        monitor.join();
        check(errors.isEmpty(), tag + ": no unexpected exceptions " + errors);
        eq(0, violations.get(), tag + ": admission counter never above its cap (" + samples.get() + " samples, max "
                + maxSeen.get() + " <= " + capPerCounter + ")");
        check(refused.get() > 0, tag + ": the budget was hit (" + refused.get() + " refusals)");
        // quiescent: used == sum of live charges == site sums == owner sums
        long live = 0;
        for (List<Charge> m : leftovers) for (Charge c : m) live += c.bytes();
        eq(live, l.used.get(), tag + ": used == sum of live charges' bytes");
        invariantsQuiescent(l, tag + " (live)");
        for (List<Charge> m : leftovers) for (Charge c : m) l.release(c);
        eq(0, l.used.get(), tag + ": used 0 after releasing everything");
        eq(0, l.liveCharges.sum(), tag + ": live charge count 0");
        invariantsQuiescent(l, tag + " (empty)");
        for (Owner o : owners) eq(0, o.held(), tag + ": owner " + o + " held 0");
        System.out.println("  info: " + tag + " " + threads + " threads x " + ops + " ops in " + ms + " ms, refusals "
                + refused.get() + ", monitor samples " + samples.get());
    }

    static void t18_stressSingleSum() throws Exception {
        section("t18 concurrency stress, D1 single sum");
        Ledger l = ledger(Mode.D1, 64 * MiB, false);
        Site[] ss = { Site.of("t18.a", "FA", Site.Role.D1), Site.of("t18.b", "FB", Site.Role.D1),
                      Site.of("t18.s", "FA", Site.Role.SIMPLE) };
        stress(l, ss, 64 * MiB, "D1");
        l.shutdown();
    }

    static void t19_stressPerFamily() throws Exception {
        section("t19 concurrency stress, PERSITE and PARTITION per-family caps");
        Site[] ss = { Site.of("t19.a", "FA", Site.Role.D1), Site.of("t19.b", "FB", Site.Role.D1) };
        Ledger p = ledger(Mode.PERSITE, 32 * MiB, false);
        stress(p, ss, 32 * MiB, "PERSITE");
        p.shutdown();
        Ledger q = ledger(Mode.PARTITION, 64 * MiB, false);
        stress(q, ss, 32 * MiB, "PARTITION");
        q.shutdown();
    }

    static void t22_erratum() {
        section("t22 F1 erratum: E-Q2 coincident SIMPLE point skipped by D1 modes; E-Q7 PARTITION cap B/k");
        Site co = site("EQ2", Site.Role.SIMPLE_COINCIDENT);
        Site d1 = site("EQ2", Site.Role.D1);
        for (Mode m : new Mode[] {Mode.D1, Mode.D1_NOGC, Mode.D14}) {
            Ledger l = ledger(m, 64 * MiB, false);
            Owner o = l.owner(Owner.Kind.CONN, "x");
            check(l.charge(co, o, 1 * MiB, null, false).isNoop(), m + ": coincident SIMPLE point is NOOP");
            Charge c = l.charge(d1, o, 1 * MiB, null, false);
            eq(1 * MiB, l.used.get(), m + ": only the D1 point is charged");
            l.release(c); l.shutdown();
        }
        for (Mode m : new Mode[] {Mode.SIMPLE}) {
            Ledger l = ledger(m, 64 * MiB, false);
            Owner o = l.owner(Owner.Kind.CONN, "x");
            Charge c = l.charge(co, o, 1 * MiB, null, false);
            check(!c.isNoop(), "SIMPLE: coincident SIMPLE point is charged");
            check(l.charge(d1, o, 1 * MiB, null, false).isNoop(), "SIMPLE: D1 point is NOOP");
            l.release(c); eq(0, l.used.get(), "SIMPLE: released"); l.shutdown();
        }
        for (Mode m : new Mode[] {Mode.SIMPLE_PLUS, Mode.BREAKER, Mode.THROWER, Mode.PERSITE, Mode.PARTITION, Mode.OFF})
            check((m.roles & Site.Role.SIMPLE_COINCIDENT.bit) == 0, m + ": coincident SIMPLE role off");
        final long B = 12 * MiB;
        for (int k : new int[] {1, 2, 3, 4}) {
            Config c = Config.forTest(Mode.PARTITION, B);
            c.startReaper = false; c.disableExplicitGc = Boolean.FALSE; c.families = k;
            Ledger l = new Ledger(c);
            eq(B / k, l.familyCap, "PARTITION k=" + k + ": family cap = B/k");
            l.shutdown();
        }
        Config c = Config.forTest(Mode.PERSITE, B);
        c.startReaper = false; c.disableExplicitGc = Boolean.FALSE; c.families = 3;
        Ledger l = new Ledger(c);
        eq(B, l.familyCap, "PERSITE ignores k: family cap = B");
        l.shutdown();
    }

    static void t20_offInstance() {
        section("t20 OFF instance: no effect");
        Ledger l = ledger(Mode.OFF, 1, true);
        Site s = Site.of("t20", "F", Site.Role.D1, Site.Role.SIMPLE, Site.Role.SIMPLE_PLUS, Site.Role.BREAKER, Site.Role.THROWER);
        Owner o = l.owner(Owner.Kind.CONN, "o");
        Charge c = l.charge(s, o, Long.MAX_VALUE / 4, new byte[100], true);
        check(c.isNoop(), "OFF: charge returns NOOP for every role");
        l.grow(c, 1L << 40, true); l.release(c);
        Batch b = l.batch(s, o, 1); b.add(1L << 40); b.close();
        eq(0, l.used.get(), "OFF: used stays 0");
        eq(0, l.refs.size(), "OFF: no phantom refs");
        eq(0, l.budget(), "OFF: no budget");
        check(l.outputDir() == null, "OFF: no output files");
    }

    static void t21_diagDump() throws Exception {
        section("t21 diagnostic run: dumpHeap(live) the first time used >= 0.9 B");
        File dir = new File(tmpRoot, "t21");
        dir.mkdirs();
        File hprof = new File(dir, "diag.hprof");
        Config c = Config.forTest(Mode.D1, 10 * MiB);
        c.startReaper = false; c.diagHprof = hprof.getPath(); c.outDir = dir.getPath(); c.disableExplicitGc = false;
        Ledger l = new Ledger(c);
        Site s = site("DG", Site.Role.D1);
        Owner o = l.owner(Owner.Kind.CONN, "d");
        Charge a = l.charge(s, o, 8 * MiB, null, false);
        Thread.sleep(300);
        check(!hprof.exists(), "no dump below 0.9 B");
        Charge b = l.charge(s, o, MiB + 1, null, false);
        long end = System.currentTimeMillis() + 30000;
        while (System.currentTimeMillis() < end) {
            boolean doneLine = false;
            for (String x : readLinesSafe(new File(dir, "ledger.log"))) if (x.contains("DIAG_DUMP_DONE")) doneLine = true;
            if (doneLine) break;
            Thread.sleep(100);
        }
        check(hprof.exists() && hprof.length() > 0, "hprof written (" + hprof.length() + " B)");
        l.release(a); l.release(b);
        Charge again = l.charge(s, o, 9 * MiB + 1, null, false);
        l.release(again);
        int dumps = 0;
        for (String x : readLinesSafe(new File(dir, "ledger.log"))) if (x.contains("DIAG_DUMP_START")) dumps++;
        eq(1, dumps, "exactly one dump per run");
        hprof.delete();
        l.shutdown();
    }

    static List<String> readLinesSafe(File f) {
        try { return readLines(f); } catch (Exception e) { return new ArrayList<String>(); }
    }

    // ------------------------------------------------------------------ separate-JVM groups

    static void t30_disableExplicitGc() {
        section("t30 -XX:+DisableExplicitGC: detected; GC assist skipped; refused without the bounded wait");
        check("true".equals(Config.vmOption("DisableExplicitGC")), "VM flag DisableExplicitGC=true visible");
        Config c = Config.forTest(Mode.D1, 4 * MiB); c.startReaper = false;   // no override: read the VM flag
        final Ledger l = new Ledger(c);
        check(l.disableExplicitGc, "ledger detected DisableExplicitGC");
        final Site s = Site.of("t30", "F", Site.Role.D1);
        final Owner o = l.owner(Owner.Kind.CONN, "o");
        byte[] h = new byte[(int) (3 * MiB)];
        l.charge(s, o, Sizes.array(h.length), h, true);
        h = null;
        long t0 = System.nanoTime();
        LedgerFullException e = expectFull(new Runnable() { public void run() { l.charge(s, o, 2 * MiB, null, true); } });
        long ms = (System.nanoTime() - t0) / 1000000;
        check(e != null, "refused (dead holder not collected: no System.gc())");
        eq(0, l.gcRequests.get(), "no GC requested");
        eq(0, l.gcAssists.get(), "no GC assist");
        check(ms < 100, "no bounded wait (" + ms + " ms)");
        l.shutdown();
    }

    static void t40_breaker() throws Exception {
        section("t40 BREAKER: admit iff heap used + request <= 0.95 x Xmx; G1-only filler strategy");
        long xmx = Runtime.getRuntime().maxMemory();
        Config c = Config.forTest(Mode.BREAKER, 1); c.startReaper = false; c.xmx = xmx;
        final Ledger l = new Ledger(c);
        final Site bs = Site.of("t40.check", "F", Site.Role.BREAKER);
        Site d1 = Site.of("t40.d1", "F", Site.Role.D1);
        final Owner o = l.owner(Owner.Kind.CONN, "o");
        check(l.charge(d1, o, 100, null, false).isNoop(), "D1 site NOOP in BREAKER");
        Charge ok = l.charge(bs, o, 1024, null, false);
        check(!ok.isNoop(), "small request admitted (check-only handle)");
        eq(0, l.used.get(), "BREAKER charges nothing");
        final long limit = (long) (0.95 * xmx);
        // live data: request that cannot fit even after a GC -> refused on every collector
        LedgerFullException e = expectFull(new Runnable() { public void run() {
            l.charge(bs, o, limit, null, true); } });
        check(e != null, "request >= 0.95 x Xmx refused");
        if (e != null) eq(limit, e.budget, "refusal reports 0.95 x Xmx as the cap");
        // garbage in the young generation, request that fits only after a young GC
        java.lang.management.MemoryMXBean mb = ManagementFactory.getMemoryMXBean();
        long g1Before = l.breakerG1Runs.get();
        for (int i = 0; i < 40; i++) keep = new byte[(int) MiB];   // ~40 MiB garbage
        keep = null;
        long u = mb.getHeapMemoryUsage().getUsed();
        final long req = limit - u + MiB;                          // exceeds the limit at the current used heap
        boolean admitted;
        try { l.charge(bs, o, req, null, true); admitted = true; } catch (LedgerFullException x) { admitted = false; }
        if (Sizes.G1) {
            check(l.breakerG1Runs.get() == g1Before + 1, "G1: filler strategy ran once");
            check(admitted, "G1: admitted after the induced young GC freed garbage");
        } else {
            eq(g1Before, l.breakerG1Runs.get(), "non-G1: no strategy");
            check(!admitted, "non-G1 (Parallel/CMS): refused, used heap includes garbage");
        }
        // grow on a check-only handle re-checks
        final Charge h = ok;
        check(expectFull(new Runnable() { public void run() { l.grow(h, limit, false); } }) != null, "grow re-checks the heap");
        System.out.println("  info: xmx=" + xmx + " heapUsedBefore=" + u + " req=" + req + " admitted=" + admitted
                + " g1Runs=" + l.breakerG1Runs.get() + " refusals=" + l.refusals.sum());
        l.shutdown();
    }

    static void t50_staticMode(Mode m) {
        section("t50 node ledger from system properties: mode " + m);
        check(Ledger.nodeMode() == m, "node mode = " + m);
        Site d1 = Site.of("t50.d1", "F", Site.Role.D1);
        Site simple = Site.of("t50.simple", "F", Site.Role.SIMPLE);
        Site br = Site.of("t50.breaker", "F", Site.Role.BREAKER);
        check(Ledger.on(d1) == ((m.roles & d1.roles) != 0), "on(D1 site)");
        check(Ledger.on(simple) == ((m.roles & simple.roles) != 0), "on(SIMPLE site)");
        check(Ledger.on(br) == ((m.roles & br.roles) != 0), "on(BREAKER site)");
        boolean anyThread = false;
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().startsWith("a18-ledger")) anyThread = true;
        if (m == Mode.OFF) {
            check(!anyThread, "OFF: no a18-ledger threads");
            check(Ledger.node().charge(d1, null, 1L << 40, null, true).isNoop(), "OFF: node charge is NOOP");
            check(Ledger.node().outputDir() == null, "OFF: no output dir");
        } else {
            check(anyThread, m + ": ledger threads started");
            check(Ledger.node().outputDir() != null, m + ": output dir " + Ledger.node().outputDir());
            try {
                Object v = ManagementFactory.getPlatformMBeanServer().getAttribute(
                        new javax.management.ObjectName("a18.ledger:type=Ledger"), "Mode");
                check(m.name().equals(v), "JMX a18.ledger:type=Ledger Mode attribute");
            } catch (Exception e) { check(false, "JMX bean: " + e); }
        }
    }

    // ------------------------------------------------------------------ micro-benchmarks (numbers reported only)

    static final Site BENCH = Site.of("bench.d1", "B", Site.Role.D1);
    static long sink;

    static long work(long i) { return (i * 0x9E3779B97F4A7C15L) ^ (i >>> 7); }

    static long baseLoop(long n) {
        long s = 0;
        for (long i = 0; i < n; i++) s += work(i);
        return s;
    }

    static long guardedLoop(long n) {
        long s = 0;
        for (long i = 0; i < n; i++) {
            if (Ledger.on(BENCH)) {
                Charge c = Ledger.node().charge(BENCH, null, 64, null, false);
                Ledger.node().release(c);
            }
            s += work(i);
        }
        return s;
    }

    static long chargeReleaseLoop(long n, Owner o) {
        long s = 0;
        Ledger l = Ledger.node();
        for (long i = 0; i < n; i++) {
            if (Ledger.on(BENCH)) {
                Charge c = l.charge(BENCH, o, 64, null, false);
                l.release(c);
            }
            s += work(i);
        }
        return s;
    }

    static double timeNs(int which, long n, Owner o) {
        long t0 = System.nanoTime();
        long r = which == 0 ? baseLoop(n) : which == 1 ? guardedLoop(n) : chargeReleaseLoop(n, o);
        long dt = System.nanoTime() - t0;
        sink += r;
        return (double) dt / n;
    }

    static double median(double[] a) { double[] b = a.clone(); Arrays.sort(b); return b[b.length / 2]; }

    static void benchOff() {
        section("bench-off: guard cost in OFF mode (ns/op; base = loop body only)");
        long n = 200_000_000L;
        for (int w = 0; w < 5; w++) { timeNs(0, n / 10, null); timeNs(1, n / 10, null); }
        int reps = 7;
        double[] base = new double[reps], guard = new double[reps];
        for (int r = 0; r < reps; r++) { base[r] = timeNs(0, n, null); guard[r] = timeNs(1, n, null); }
        System.out.printf("  RESULT bench-off base   median %.3f ns/op  runs %s%n", median(base), Arrays.toString(round(base)));
        System.out.printf("  RESULT bench-off guard  median %.3f ns/op  runs %s%n", median(guard), Arrays.toString(round(guard)));
        System.out.printf("  RESULT bench-off delta  %.3f ns/op (%.2f %%)%n", median(guard) - median(base),
                100 * (median(guard) - median(base)) / median(base));
        System.out.println("  sink " + (sink & 1));
    }

    static void benchD1() throws Exception {
        section("bench-d1: charge+release cost in D1 (ns/op; single thread and 8 threads)");
        final Owner o = Ledger.node().owner(Owner.Kind.CONN, "bench");
        long n = 20_000_000L;
        for (int w = 0; w < 5; w++) { timeNs(0, n / 10, o); timeNs(2, n / 10, o); }
        int reps = 5;
        double[] base = new double[reps], cr = new double[reps];
        for (int r = 0; r < reps; r++) { base[r] = timeNs(0, n, o); cr[r] = timeNs(2, n, o); }
        System.out.printf("  RESULT bench-d1 base            median %.3f ns/op%n", median(base));
        System.out.printf("  RESULT bench-d1 charge+release  median %.3f ns/op  runs %s%n", median(cr), Arrays.toString(round(cr)));
        final int threads = 8;
        final long per = 5_000_000L;
        final CountDownLatch go = new CountDownLatch(1), done = new CountDownLatch(threads);
        for (int t = 0; t < threads; t++) {
            new Thread(new Runnable() { public void run() {
                try { go.await(); chargeReleaseLoop(per, o); } catch (InterruptedException e) { /* */ } finally { done.countDown(); }
            }}).start();
        }
        long t0 = System.nanoTime();
        go.countDown(); done.await();
        double ns = (double) (System.nanoTime() - t0) / per;
        System.out.printf("  RESULT bench-d1 8 threads       %.3f ns per op per thread (wall / ops-per-thread)%n", ns);
        eq(0, Ledger.node().used.get(), "bench left nothing charged");
    }

    static double[] round(double[] a) {
        double[] b = new double[a.length];
        for (int i = 0; i < a.length; i++) b[i] = Math.round(a[i] * 1000) / 1000.0;
        return b;
    }
}
