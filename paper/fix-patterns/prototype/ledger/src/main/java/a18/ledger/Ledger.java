package a18.ledger;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.ref.PhantomReference;
import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.LongSupplier;

/**
 * The A18 holder-placed byte ledger (DESIGN.md §2). One node-wide instance per JVM ({@link #node()}), configured by
 * system properties at class initialization; the mode is a static final so {@link #on(Site)} folds in the JIT.
 *
 * <p>Hook pattern:
 * <pre>
 *   if (Ledger.on(SITE)) { c = Ledger.node().charge(SITE, owner, Sizes.array(n), buf, mayBlock); }
 *   ... later, at the holder's release point:  Ledger.node().release(c);
 * </pre>
 */
public final class Ledger {

    // ------------------------------------------------------------------ node instance and static guard

    static final ThreadLocal<Owner> CURRENT = new ThreadLocal<Owner>();
    private static final Ledger NODE;
    private static final int NODE_ROLES;
    private static final Mode NODE_MODE;

    static {
        Config c = Config.fromSystemProperties();
        NODE_MODE = c.mode;
        NODE_ROLES = c.mode.roles;
        NODE = new Ledger(c);
    }

    /** The node-wide ledger. */
    public static Ledger node() { return NODE; }

    /** Guard for hooks: true iff the node mode uses this site. Static final per mode; JIT-folded. */
    public static boolean on(Site s) { return (NODE_ROLES & s.roles) != 0; }

    /** The node mode. */
    public static Mode nodeMode() { return NODE_MODE; }

    /** The owner of the innermost open {@link Scope} on this thread, or null outside any scope. */
    public static Owner currentOwner() { return CURRENT.get(); }

    // ------------------------------------------------------------------ state

    static final class SiteState {
        final Site site;
        final LongAdder held = new LongAdder();
        volatile Reclaimer reclaimer;
        SiteState(Site s) { site = s; }
    }

    static final class FamilyState {
        final String family;
        final AtomicLong held = new AtomicLong();
        FamilyState(String f) { family = f; }
    }

    static final class PhantomCharge extends PhantomReference<Object> {
        final Charge charge;
        PhantomCharge(Object holder, ReferenceQueue<Object> q, Charge c) { super(holder, q); charge = c; }
    }

    private static final class Ext {
        final String name; final LongSupplier used;
        Ext(String n, LongSupplier u) { name = n; used = u; }
    }

    final Config cfg;
    final Mode mode;
    final int roles;
    final long budget;
    /** Admission cap per family: B (PERSITE), B/k (PARTITION, k = cfg.families; F1 erratum E-Q7); unused otherwise. */
    final long familyCap;
    final long xmx;

    final AtomicLong used = new AtomicLong();
    final ConcurrentHashMap<Site, SiteState> sites = new ConcurrentHashMap<Site, SiteState>();
    final ConcurrentHashMap<String, FamilyState> families = new ConcurrentHashMap<String, FamilyState>();
    final ConcurrentHashMap<String, Owner> owners = new ConcurrentHashMap<String, Owner>();
    private final AtomicLong ownerSeq = new AtomicLong();
    private final Owner system;
    private volatile Ext[] externals = new Ext[0];

    final ReferenceQueue<Object> queue = new ReferenceQueue<Object>();
    final Set<PhantomCharge> refs = ConcurrentHashMap.newKeySet();
    final AtomicLong phantomBytes = new AtomicLong();

    final LongAdder refusals = new LongAdder();
    final LongAdder liveCharges = new LongAdder();
    final LongAdder reaperReleased = new LongAdder();
    final LongAdder explicitIgnored = new LongAdder();
    final AtomicLong gcRequests = new AtomicLong();
    final AtomicLong gcAssists = new AtomicLong();
    final AtomicLong assistStwNanos = new AtomicLong();
    final AtomicLong reclaims = new AtomicLong();
    final AtomicLong reclaimedBytes = new AtomicLong();
    final AtomicLong victimActions = new AtomicLong();
    final AtomicLong breakerG1Runs = new AtomicLong();

    private final ReentrantLock slow = new ReentrantLock();
    final boolean disableExplicitGc;
    private volatile long lastGcRequestNanos;
    private volatile boolean gcRequestedEver;
    private volatile long lastRefusalNanos;
    private volatile boolean refusedEver;
    private long lastVictimActionNanos;              // guarded by slow
    private boolean victimActedEver;                 // guarded by slow
    private Owner pausedVictim;                      // guarded by slow

    private final AtomicBoolean diagDone = new AtomicBoolean();
    private final Output out;
    private final List<Thread> threads = new ArrayList<Thread>();
    private final List<ScheduledExecutorService> execs = new ArrayList<ScheduledExecutorService>();
    private final Semaphore gcSignal = new Semaphore(0);
    private volatile Thread gcThread;
    private volatile ScheduledExecutorService d14Exec;
    private volatile boolean shutdown;

    private final MemoryMXBean memBean = ManagementFactory.getMemoryMXBean();
    private final boolean g1 = Sizes.G1;
    private final GarbageCollectorMXBean g1Young = findYoung();
    private static volatile Object fillerSink;

    Ledger(Config cfg) {
        this.cfg = cfg;
        this.mode = cfg.mode;
        this.roles = cfg.mode.roles;
        this.xmx = cfg.xmx;
        this.budget = cfg.mode == Mode.OFF ? 0 : cfg.resolvedBudget();
        this.familyCap = mode == Mode.PARTITION ? budget / Math.max(1, cfg.families) : budget;
        this.system = new Owner(this, Owner.Kind.SYSTEM, "pool", ownerSeq.getAndIncrement());
        owners.put(system.key, system);
        Boolean d = cfg.disableExplicitGc;
        this.disableExplicitGc = d != null ? d : "true".equals(Config.vmOption("DisableExplicitGC"));

        Output o = null;
        if (mode != Mode.OFF && cfg.outDir != null) {
            try { o = new Output(cfg.outDir); } catch (Exception e) {
                System.err.println("a18-ledger: cannot open output dir " + cfg.outDir + ": " + e);
            }
        }
        this.out = o;
        if (mode == Mode.OFF) return; // OFF: no threads, no files, no JMX

        if (mode.charges() && cfg.startReaper) startReaper();
        if (out != null) {
            ScheduledExecutorService csv = Executors.newSingleThreadScheduledExecutor(daemon("a18-ledger-csv"));
            execs.add(csv);
            csv.scheduleAtFixedRate(new Runnable() { public void run() { writeCsvRow(); } },
                    cfg.csvPeriodMs, cfg.csvPeriodMs, TimeUnit.MILLISECONDS);
            out.event("-", "-", 0, 0, budget, mode, "START xmx=" + xmx + ",h=" + cfg.h + ",ccache=" + cfg.cCache
                    + ",lbase=" + cfg.lBase + ",families=" + cfg.families + ",familyCap=" + familyCap + ",disableExplicitGC=" + disableExplicitGc
                    + ",g1=" + g1 + ",g1region=" + Sizes.G1_REGION);
            out.flush();
        }
        if (cfg.shutdownHook) {
            Runtime.getRuntime().addShutdownHook(new Thread(new Runnable() {
                public void run() { writeCsvRow(); }
            }, "a18-ledger-shutdown"));
        }
        if (cfg.registerJmx) registerJmx();
    }

    // ------------------------------------------------------------------ owners, scopes, sites

    /** The owner for (kind, id); a new one is created if none is open. */
    public Owner owner(final Owner.Kind kind, final String id) {
        if (kind == Owner.Kind.SYSTEM) return system;
        final String key = kind + ":" + Output.clean(id);
        for (;;) {
            Owner o = owners.get(key);
            if (o != null && !o.closed) return o;
            Owner n = new Owner(this, kind, id, ownerSeq.getAndIncrement());
            if (o == null ? owners.putIfAbsent(key, n) == null : owners.replace(key, o, n)) return n;
        }
    }

    /** The SYSTEM owner (pools, e.g. the HB-S8 chunk pool). Never a D14 victim. */
    public Owner systemOwner() { return system; }

    /** Opens a thread-local attribution scope; close it (try-with-resources) to restore the previous owner. */
    public Scope scope(Owner o) {
        Owner prev = CURRENT.get();
        CURRENT.set(o);
        return new Scope(prev);
    }

    void maybeRemove(Owner o) {
        if (o != null && o.closed && o.kind != Owner.Kind.SYSTEM && o.held.sum() == 0) owners.remove(o.key, o);
    }

    SiteState state(Site s) {
        SiteState st = sites.get(s);
        if (st == null) {
            SiteState n = new SiteState(s);
            st = sites.putIfAbsent(s, n);
            if (st == null) st = n;
        }
        return st;
    }

    private FamilyState family(String f) {
        FamilyState st = families.get(f);
        if (st == null) {
            FamilyState n = new FamilyState(f);
            st = families.putIfAbsent(f, n);
            if (st == null) st = n;
        }
        return st;
    }

    /** True iff this ledger's mode uses the site (instance form of {@link #on(Site)}). */
    public boolean enabled(Site s) { return (roles & s.roles) != 0; }

    public Mode mode() { return mode; }

    public long budget() { return budget; }

    // ------------------------------------------------------------------ charge / grow / release / transfer

    /**
     * Charges {@code bytes} at {@code s} to {@code o} (null = the current scope's owner, else "OTHER:unattributed").
     * A phantom reference is registered on {@code holder} if it is non-null and bytes >= 64 KiB (§2.2); pass null
     * for pooled holders. In modes that do not use the site, returns {@link Charge#NOOP}.
     *
     * @throws LedgerFullException if the when-full sequence (§2.5) cannot admit the bytes
     */
    public Charge charge(Site s, Owner o, long bytes, Object holder, boolean mayBlock) {
        return charge0(s, o, bytes, holder, mayBlock, false);
    }

    Charge charge0(Site s, Owner o, long bytes, Object holder, boolean mayBlock, boolean forcePhantom) {
        if ((roles & s.roles) == 0) return Charge.NOOP;
        if (bytes < 0) throw new IllegalArgumentException("bytes < 0");
        if (o == null) o = resolveOwner();
        SiteState ss = state(s);
        if (mode == Mode.BREAKER) {
            breakerCheck(s, o, bytes);
            return new Charge(this, s, ss, null, o, 0, true);
        }
        FamilyState fs = mode.perFamily() ? family(s.family) : null;
        admit(s, ss, fs, o, bytes, mayBlock);
        Charge c = new Charge(this, s, ss, fs, o, bytes, false);
        ss.held.add(bytes);
        o.held.add(bytes);
        liveCharges.increment();
        if (holder != null && (forcePhantom || bytes >= cfg.phantomMinBytes)) {
            synchronized (c) {
                PhantomCharge r = new PhantomCharge(holder, queue, c);
                c.ref = r;
                refs.add(r);
                phantomBytes.addAndGet(bytes);
            }
        }
        maybeDiagDump();
        return c;
    }

    /**
     * Changes a charge by {@code delta}. A positive delta goes through admission (and may throw
     * {@link LedgerFullException}, leaving the charge unchanged); a negative one is a partial release.
     * No-op on a released charge or on NOOP. On a BREAKER handle a positive delta re-checks the heap.
     */
    public void grow(Charge c, long delta, boolean mayBlock) {
        if (c == null || c.ledger != this || delta == 0) return;
        if (c.checkOnly) {
            if (delta > 0) breakerCheck(c.site, c.owner, delta);
            return;
        }
        if (delta < 0) {
            if (mode == Mode.THROWER) { explicitIgnored.increment(); return; }
            long d; Owner o;
            synchronized (c) {
                if (c.released) return;
                d = Math.min(-delta, c.bytes.get());
                c.bytes.addAndGet(-d);
                o = c.owner;
                o.held.add(-d);
                c.ss.held.add(-d);
                if (c.ref != null) phantomBytes.addAndGet(-d);
            }
            unreserve(c.fs, d);
            maybeRemove(o);
            return;
        }
        synchronized (c) { if (c.released) return; }
        admit(c.site, c.ss, c.fs, c.owner, delta, mayBlock);
        boolean undo = false;
        synchronized (c) {
            if (c.released) undo = true;
            else {
                c.bytes.addAndGet(delta);
                c.owner.held.add(delta);
                c.ss.held.add(delta);
                if (c.ref != null) phantomBytes.addAndGet(delta);
            }
        }
        if (undo) unreserve(c.fs, delta);
        else maybeDiagDump();
    }

    /**
     * Explicit release (§2.4): idempotent (getAndSet(0)); clears the charge's phantom reference.
     * In THROWER mode explicit release is ignored (counted): THROWER releases by phantom fallback only (§2.1).
     */
    public void release(Charge c) {
        if (c == null || c.ledger != this || c.checkOnly) return;
        if (mode == Mode.THROWER) { explicitIgnored.increment(); return; }
        releaseInternal(c, false);
    }

    void releaseInternal(Charge c, boolean viaPhantom) {
        long b; Owner o;
        synchronized (c) {
            if (c.released) return;
            c.released = true;
            b = c.bytes.getAndSet(0);
            o = c.owner;
            PhantomCharge r = c.ref;
            if (r != null) {
                r.clear();          // JDK 8 keeps a phantom-reachable referent until the ref is cleared
                refs.remove(r);
                phantomBytes.addAndGet(-b);
                c.ref = null;
            }
        }
        if (b != 0) {
            unreserve(c.fs, b);
            c.ss.held.add(-b);
            o.held.add(-b);
        }
        liveCharges.decrement();
        if (viaPhantom) reaperReleased.add(b);
        maybeRemove(o);
    }

    /** Net-zero re-attribution of a charge (§2.3 HB-S8 pooled chunk: SYSTEM <-> region owner). Never refused. */
    public void transfer(Charge c, Owner to) {
        if (c == null || c.ledger != this || to == null) return;
        Owner from;
        synchronized (c) {
            if (c.released) return;
            from = c.owner;
            if (from == to) return;
            long b = c.bytes.get();
            from.held.add(-b);
            to.held.add(b);
            c.owner = to;
        }
        maybeRemove(from);
    }

    /** A batch of tiny charges with the given quantum (§2.2; default {@link Batch#DEFAULT_QUANTUM}), mayBlock = true. */
    public Batch batch(Site s, Owner o, long quantum) { return batch(s, o, quantum, null, true); }

    /** As {@link #batch(Site, Owner, long)}, with the request's holder object for the batch's one phantom reference. */
    public Batch batch(Site s, Owner o, long quantum, Object holder, boolean mayBlock) {
        if (o == null) o = resolveOwner();
        return new Batch(this, s, o, quantum, holder, mayBlock, enabled(s) && mode.charges());
    }

    public void registerReclaimer(Site s, Reclaimer r) { state(s).reclaimer = r; }

    /** Adds a flush-only pool counter (memtable heap pool, RS memstore size) to the sum (single-sum modes only). */
    public synchronized void registerExternal(String name, LongSupplier usedBytes) {
        Ext[] a = externals;
        Ext[] n = new Ext[a.length + 1];
        System.arraycopy(a, 0, n, 0, a.length);
        n[a.length] = new Ext(Output.clean(name), usedBytes);
        externals = n;
    }

    /**
     * Drift check (§5.1 (a)): compares the site's held bytes with an independent recount of its live holders;
     * writes {@code epoch site held recount diff} to ledger-recount.log and returns held - recount.
     */
    public long recount(Site s, LongSupplier independentRecount) {
        long rc = independentRecount.getAsLong();
        long held = state(s).held.sum();
        if (out != null) { out.recount(s.name, held, rc); out.flush(); }
        return held - rc;
    }

    /** Bytes the site can still be charged before the when-full sequence starts (Long.MAX_VALUE if uncapped). */
    public long headroom(Site s) {
        if (!mode.charges()) return Long.MAX_VALUE;
        if (mode.perFamily()) return familyCap - family(s.family).held.get();
        return budget - used.get() - externalSum();
    }

    // ------------------------------------------------------------------ admission

    private Owner resolveOwner() {
        Owner c = CURRENT.get();
        return c != null ? c : owner(Owner.Kind.OTHER, "unattributed");
    }

    long externalSum() {
        long s = 0;
        for (Ext e : externals) s += e.used.getAsLong();
        return s;
    }

    /** CAS admission (as Bits.tryReserveMemory): single sum incl. externals, or one counter per family. */
    boolean tryReserve(FamilyState fs, long bytes) {
        if (fs != null) {
            AtomicLong h = fs.held;
            for (;;) {
                long u = h.get();
                if (u + bytes > familyCap) return false;
                if (h.compareAndSet(u, u + bytes)) { used.addAndGet(bytes); return true; }
            }
        }
        long ext = externals.length == 0 ? 0 : externalSum();
        for (;;) {
            long u = used.get();
            if (u + ext + bytes > budget) return false;
            if (used.compareAndSet(u, u + bytes)) return true;
        }
    }

    void unreserve(FamilyState fs, long bytes) {
        if (bytes == 0) return;
        used.addAndGet(-bytes);
        if (fs != null) fs.held.addAndGet(-bytes);
    }

    private void admit(Site s, SiteState ss, FamilyState fs, Owner o, long bytes, boolean mayBlock) {
        if (tryReserve(fs, bytes)) return;
        Runnable action = null;
        boolean ok;
        WhenFull wf = new WhenFull();
        ok = whenFull(s, ss, fs, bytes, mayBlock, wf);
        action = wf.action;
        if (!ok) {
            LedgerFullException e = refuse(s.name, o, bytes, fs);
            if (action != null) action.run(); // D14 victim action outside the slow-path lock
            throw e;
        }
    }

    private static final class WhenFull { Runnable action; }

    /** §2.5 steps 1-3 and the D14 decision of step 4. Returns true if the bytes were reserved. */
    private boolean whenFull(Site s, SiteState ss, FamilyState fs, long bytes, boolean mayBlock, WhenFull wf) {
        // 1. Drain the reference queue with poll() and retry.
        if (drain() > 0 && tryReserve(fs, bytes)) return true;
        boolean locked;
        if (mayBlock) { slow.lock(); locked = true; } else locked = slow.tryLock();
        if (!locked) return tryReserve(fs, bytes);
        try {
            if (tryReserve(fs, bytes)) return true;
            // 2. Reclaimer: run once and retry.
            Reclaimer r = ss.reclaimer;
            if (r != null) {
                long got = 0;
                try { got = r.reclaim(s, bytes); } catch (RuntimeException e) {
                    if (out != null) out.event(s.name, "-", bytes, 0, budget, mode, "RECLAIM_ERROR:" + Output.clean(e.toString()));
                }
                reclaims.incrementAndGet();
                if (got > 0) reclaimedBytes.addAndGet(got);
                if (out != null) out.event(s.name, "-", got, admissionUsed(fs), cap(fs), mode, "RECLAIM");
                drain();
                if (tryReserve(fs, bytes)) return true;
            }
            // 3. GC assist, gated: mayBlock, phantom-tracked bytes >= request, DisableExplicitGC false (R-M7).
            if (mayBlock && mode.gcAssist() && !disableExplicitGc && phantomBytes.get() >= bytes) {
                requestGc();
                long sleep = 1;
                for (int i = 0; i < 9; i++) {           // 1, 2, ..., 256 ms: <= 511 ms, as Bits
                    try { Thread.sleep(sleep); } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        break;
                    }
                    drain();
                    if (tryReserve(fs, bytes)) return true;
                    sleep <<= 1;
                }
            }
            // 4. Policy. D14: decide on the largest-owner action here, act after the lock is released.
            if (mode == Mode.D14) wf.action = d14Decide();
            return false;
        } finally {
            slow.unlock();
        }
    }

    private LedgerFullException refuse(String site, Owner o, long bytes, FamilyState fs) {
        long u = admissionUsed(fs), b = cap(fs);
        return refuse(site, o, bytes, u, b);
    }

    private LedgerFullException refuse(String site, Owner o, long bytes, long u, long b) {
        refusals.increment();
        lastRefusalNanos = System.nanoTime();
        refusedEver = true;
        if (out != null) out.event(site, o.key, bytes, u, b, mode, "REFUSE");
        return new LedgerFullException(site, o.key, bytes, u, b, mode);
    }

    private long admissionUsed(FamilyState fs) {
        return fs != null ? fs.held.get() : used.get() + (externals.length == 0 ? 0 : externalSum());
    }

    private long cap(FamilyState fs) { return fs != null ? familyCap : budget; }

    /** Polls the reference queue and releases every enqueued charge; returns the number processed. */
    int drain() {
        int n = 0;
        Reference<?> r;
        while ((r = queue.poll()) != null) {
            releaseInternal(((PhantomCharge) r).charge, true);
            n++;
        }
        return n;
    }

    // ------------------------------------------------------------------ GC assist

    /** At most one System.gc() per 2 s, on the dedicated a18-ledger-gc thread. Called under the slow lock. */
    private void requestGc() {
        long now = System.nanoTime();
        if (gcRequestedEver && now - lastGcRequestNanos < TimeUnit.MILLISECONDS.toNanos(cfg.gcMinIntervalMs)) return;
        gcRequestedEver = true;
        lastGcRequestNanos = now;
        gcRequests.incrementAndGet();
        if (gcThread == null) {
            Thread t = daemon("a18-ledger-gc").newThread(new Runnable() {
                public void run() {
                    while (!shutdown) {
                        try { gcSignal.acquire(); } catch (InterruptedException e) { return; }
                        if (shutdown) return;
                        long t0 = System.nanoTime();
                        System.gc();
                        long dt = System.nanoTime() - t0;
                        gcAssists.incrementAndGet();
                        assistStwNanos.addAndGet(dt);
                        if (out != null) out.event("-", "-", phantomBytes.get(), used.get(), budget, mode,
                                "GC_ASSIST ms=" + TimeUnit.NANOSECONDS.toMillis(dt));
                    }
                }
            });
            synchronized (threads) { threads.add(t); }
            gcThread = t;
            t.start();
        }
        gcSignal.release();
    }

    // ------------------------------------------------------------------ D14

    /** Under the slow lock. Returns the victim action to run after unlock, or null. */
    private Runnable d14Decide() {
        long now = System.nanoTime();
        if (victimActedEver && now - lastVictimActionNanos < TimeUnit.MILLISECONDS.toNanos(cfg.victimMinIntervalMs))
            return null;                                   // at most one victim action per 100 ms
        if (pausedVictim != null) return null;             // waiting for its 5 s check
        final Owner l = largest();
        if (l == null) return null;
        victimActedEver = true;
        lastVictimActionNanos = now;
        victimActions.incrementAndGet();
        final OwnerControl ctl = l.control;
        if (cfg.d14CloseAtOnce) {
            if (out != null) out.event("-", l.key, l.held.sum(), used.get(), budget, mode, "CLOSE");
            return ctl == null ? null : new Runnable() { public void run() { ctl.close(); } };
        }
        pausedVictim = l;
        if (out != null) out.event("-", l.key, l.held.sum(), used.get(), budget, mode, ctl == null ? "PAUSE_NOCONTROL" : "PAUSE");
        ScheduledExecutorService ex = d14Exec;
        if (ex == null) {
            ex = Executors.newSingleThreadScheduledExecutor(daemon("a18-ledger-d14"));
            synchronized (execs) { execs.add(ex); }
            d14Exec = ex;
        }
        final ScheduledExecutorService sched = ex;
        // Run after the slow-path lock is released: pause, then check 5 s after the pause.
        return new Runnable() { public void run() {
            try { if (ctl != null) ctl.pause(); }
            finally {
                sched.schedule(new Runnable() { public void run() { d14Check(l); } }, cfg.d14PauseMs, TimeUnit.MILLISECONDS);
            }
        } };
    }

    /** 5 s after the pause: close the victim if it is still the largest and the budget is still full, else resume it. */
    void d14Check(Owner l) {
        Runnable act = null;
        slow.lock();
        try {
            if (pausedVictim != l) return;
            pausedVictim = null;
            long now = System.nanoTime();
            boolean full = refusedEver && now - lastRefusalNanos <= TimeUnit.MILLISECONDS.toNanos(cfg.d14FullWindowMs);
            boolean largest = largest() == l;
            final OwnerControl ctl = l.control;
            victimActedEver = true;
            lastVictimActionNanos = now;
            if (full && largest) {
                victimActions.incrementAndGet();
                if (out != null) out.event("-", l.key, l.held.sum(), used.get(), budget, mode, "CLOSE");
                if (ctl != null) act = new Runnable() { public void run() { ctl.close(); } };
            } else {
                if (out != null) out.event("-", l.key, l.held.sum(), used.get(), budget, mode,
                        "RESUME full=" + full + ",largest=" + largest);
                if (ctl != null) act = new Runnable() { public void run() { ctl.resume(); } };
            }
        } finally {
            slow.unlock();
        }
        if (act != null) act.run();
    }

    /** The largest non-SYSTEM owner holding > 0 bytes; ties go to the oldest (lowest creation seq). */
    Owner largest() {
        Owner best = null;
        long bestHeld = 0;
        for (Owner o : owners.values()) {
            if (o.kind == Owner.Kind.SYSTEM) continue;
            long h = o.held.sum();
            if (h <= 0) continue;
            if (best == null || h > bestHeld || (h == bestHeld && o.seq < best.seq)) { best = o; bestHeld = h; }
        }
        return best;
    }

    // ------------------------------------------------------------------ BREAKER

    /** Admit iff MemoryMXBean heap used + request <= 0.95 x Xmx; on G1 only, induce one young GC and re-check once. */
    private void breakerCheck(Site s, Owner o, long bytes) {
        long limit = (long) (cfg.breakerFraction * xmx);
        long u = memBean.getHeapMemoryUsage().getUsed();
        if (u + bytes <= limit) return;
        if (g1 && g1Young != null) {
            if (slow.tryLock()) {
                try { g1InduceYoungGc(); breakerG1Runs.incrementAndGet(); } finally { slow.unlock(); }
            }
            u = memBean.getHeapMemoryUsage().getUsed();
            if (u + bytes <= limit) return;
        }
        throw refuse(s.name, o, bytes, u, limit);
    }

    /** ES G1OverLimitStrategy-style: allocate filler arrays until the young collection count moves (bounded by Xmx). */
    private void g1InduceYoungGc() {
        long before = g1Young.getCollectionCount();
        long region = Sizes.G1_REGION > 0 ? Sizes.G1_REGION : 1L << 20;
        int chunk = (int) Math.max(64L * 1024, region / 4);   // below region/2: not humongous, goes to eden
        long max = Math.max(1, xmx / chunk);
        for (long i = 0; i < max; i++) {
            fillerSink = new byte[chunk];
            if (g1Young.getCollectionCount() != before) break;
        }
        fillerSink = null;
    }

    private static GarbageCollectorMXBean findYoung() {
        for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans())
            if (b.getName().equals("G1 Young Generation")) return b;
        return null;
    }

    // ------------------------------------------------------------------ reaper, diagnostics, output

    private void startReaper() {
        Thread t = daemon("a18-ledger-reaper").newThread(new Runnable() {
            public void run() {
                while (!shutdown) {
                    try {
                        Reference<?> r = queue.remove(1000);
                        if (r != null) releaseInternal(((PhantomCharge) r).charge, true);
                    } catch (InterruptedException e) {
                        if (shutdown) return;
                    } catch (Throwable e) {
                        // keep reaping
                    }
                }
            }
        });
        synchronized (threads) { threads.add(t); }
        t.start();
    }

    private void maybeDiagDump() {
        final String path = cfg.diagHprof;
        if (path == null || diagDone.get() || used.get() < 0.9 * budget || !diagDone.compareAndSet(false, true)) return;
        Thread t = daemon("a18-ledger-diag").newThread(new Runnable() {
            public void run() {
                try {
                    com.sun.management.HotSpotDiagnosticMXBean hs =
                            ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class);
                    if (out != null) out.event("-", "-", used.get(), used.get(), budget, mode, "DIAG_DUMP_START " + path);
                    hs.dumpHeap(path, true);
                    if (out != null) { out.event("-", "-", used.get(), used.get(), budget, mode, "DIAG_DUMP_DONE " + path); out.flush(); }
                } catch (Throwable e) {
                    if (out != null) out.event("-", "-", 0, used.get(), budget, mode, "DIAG_DUMP_ERROR:" + Output.clean(e.toString()));
                }
            }
        });
        t.start();
    }

    /** Estimated heap footprint of the ledger's own structures (owner registry, phantom ref set, live charges). */
    long footprint() {
        long ownerBytes = Sizes.shell(4 * 4 + 8 + 2) + Sizes.shell(8) + 32 + 32 + 64; // Owner, LongAdder, CHM node, key
        long refBytes = Sizes.shell(4 * 4 + 4) + 32;                                   // PhantomCharge + set node
        long chargeBytes = Sizes.shell(4 * 6 + 2) + Sizes.shell(8);                    // Charge + AtomicLong
        return owners.size() * ownerBytes + refs.size() * refBytes + liveCharges.sum() * chargeBytes
                + sites.size() * 96L + families.size() * 64L;
    }

    long reaperBacklog() {
        long n = 0;
        for (PhantomCharge r : refs) if (r.isEnqueued()) n++;
        return n;
    }

    public Snapshot snapshot() {
        Map<String, Long> sh = new TreeMap<String, Long>();
        for (SiteState st : sites.values()) sh.put(st.site.name, st.held.sum());
        Map<String, Long> fh = new TreeMap<String, Long>();
        if (mode.perFamily()) for (FamilyState f : families.values()) fh.put(f.family, f.held.get());
        else for (SiteState st : sites.values()) {
            Long p = fh.get(st.site.family);
            fh.put(st.site.family, (p == null ? 0 : p) + st.held.sum());
        }
        List<Map.Entry<String, Long>> all = new ArrayList<Map.Entry<String, Long>>();
        for (Owner o : owners.values()) {
            long h = o.held.sum();
            if (h != 0) all.add(new java.util.AbstractMap.SimpleImmutableEntry<String, Long>(o.key, h));
        }
        Collections.sort(all, new Comparator<Map.Entry<String, Long>>() {
            public int compare(Map.Entry<String, Long> a, Map.Entry<String, Long> b) { return Long.compare(b.getValue(), a.getValue()); }
        });
        List<Map.Entry<String, Long>> top = new ArrayList<Map.Entry<String, Long>>(all.subList(0, Math.min(5, all.size())));
        return new Snapshot(System.currentTimeMillis(), mode, used.get(), budget, externalSum(), phantomBytes.get(),
                refs.size(), sh, fh, top, owners.size(), liveCharges.sum(), refusals.sum(), gcRequests.get(),
                gcAssists.get(), TimeUnit.NANOSECONDS.toMillis(assistStwNanos.get()), reaperReleased.sum(),
                reaperBacklog(), reclaims.get(), reclaimedBytes.get(), victimActions.get(), explicitIgnored.sum(),
                breakerG1Runs.get(), footprint());
    }

    void writeCsvRow() {
        if (out == null) return;
        try { out.csvRow(snapshot().csvRow()); } catch (Throwable t) { /* never fail the daemon */ }
    }

    /** Output directory, or null. */
    public String outputDir() { return out == null ? null : out.dir.getPath(); }

    /** Stops this ledger's threads (tests). */
    void shutdown() {
        shutdown = true;
        for (ScheduledExecutorService e : execs) e.shutdownNow();
        ScheduledExecutorService d = d14Exec;
        if (d != null) d.shutdownNow();
        gcSignal.release();
        synchronized (threads) { for (Thread t : threads) t.interrupt(); }
        writeCsvRow();
    }

    private static ThreadFactory daemon(final String name) {
        return new ThreadFactory() {
            public Thread newThread(Runnable r) {
                Thread t = new Thread(r, name);
                t.setDaemon(true);
                return t;
            }
        };
    }

    private void registerJmx() {
        try {
            ManagementFactory.getPlatformMBeanServer().registerMBean(new Mx(this),
                    new javax.management.ObjectName("a18.ledger:type=Ledger"));
        } catch (Throwable t) {
            System.err.println("a18-ledger: JMX registration failed: " + t);
        }
    }

    static final class Mx implements LedgerMXBean {
        private final Ledger l;
        Mx(Ledger l) { this.l = l; }
        public String getMode() { return l.mode.name(); }
        public long getUsed() { return l.used.get(); }
        public long getBudget() { return l.budget; }
        public long getExternalUsed() { return l.externalSum(); }
        public long getPhantomBytes() { return l.phantomBytes.get(); }
        public long getRefusals() { return l.refusals.sum(); }
        public long getGcAssists() { return l.gcAssists.get(); }
        public long getAssistStwMillis() { return TimeUnit.NANOSECONDS.toMillis(l.assistStwNanos.get()); }
        public long getReaperReleasedBytes() { return l.reaperReleased.sum(); }
        public long getReaperBacklog() { return l.reaperBacklog(); }
        public long getReclaims() { return l.reclaims.get(); }
        public long getReclaimedBytes() { return l.reclaimedBytes.get(); }
        public long getVictimActions() { return l.victimActions.get(); }
        public long getFootprintBytes() { return l.footprint(); }
        public int getOwners() { return l.owners.size(); }
        public String getSiteHeld() { return Snapshot.join(l.snapshot().siteHeld); }
        public String getTopOwners() { return Snapshot.join(l.snapshot().topOwners); }
    }
}
