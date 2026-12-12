package a18.ledger;

import java.util.concurrent.atomic.AtomicLong;

/**
 * One charge: bytes held at one site by one owner. Mutations (grow, transfer, release) synchronize on the charge;
 * release is idempotent via getAndSet(0) (§2.1).
 */
public final class Charge {
    /** Returned where the mode does not use the site (and in OFF): every operation on it is a no-op. */
    public static final Charge NOOP = new Charge(null, null, null, null, null, 0, false);

    final Ledger ledger;
    final Site site;
    final Ledger.SiteState ss;
    final Ledger.FamilyState fs;
    volatile Owner owner;
    final AtomicLong bytes;
    /** BREAKER: a check-only handle (nothing charged); grow() re-checks the heap. */
    final boolean checkOnly;
    boolean released;            // guarded by this
    Ledger.PhantomCharge ref;    // guarded by this

    Charge(Ledger ledger, Site site, Ledger.SiteState ss, Ledger.FamilyState fs, Owner owner, long bytes, boolean checkOnly) {
        this.ledger = ledger; this.site = site; this.ss = ss; this.fs = fs; this.owner = owner;
        this.bytes = new AtomicLong(bytes); this.checkOnly = checkOnly;
    }

    public long bytes() { return bytes.get(); }
    public Owner owner() { return owner; }
    public Site site() { return site; }
    public synchronized boolean isReleased() { return released; }
    public boolean isNoop() { return this == NOOP; }
    synchronized boolean hasPhantom() { return ref != null; }
}
