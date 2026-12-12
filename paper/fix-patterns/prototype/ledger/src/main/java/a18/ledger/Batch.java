package a18.ledger;

/**
 * Batched tiny charges (§2.2; C-U3 per-cell charges). One Batch per thread and request; not thread-safe.
 * The batch reserves ahead in whole quanta (default 256 KiB), so charged - added is in [0, quantum): the slack
 * that enters delta (§5.1). Its charge carries one phantom reference on the request's holder object, if given
 * ("one holder object per request", §2.2). close() is the explicit release.
 */
public final class Batch implements AutoCloseable {
    public static final long DEFAULT_QUANTUM = 256L * 1024;

    private final Ledger ledger;
    private final Site site;
    private final Owner owner;
    private final long quantum;
    private final Object holder;
    private final boolean mayBlock;
    private final boolean active;
    private Charge charge;
    private long added;

    Batch(Ledger ledger, Site site, Owner owner, long quantum, Object holder, boolean mayBlock, boolean active) {
        if (quantum <= 0) throw new IllegalArgumentException("quantum");
        this.ledger = ledger; this.site = site; this.owner = owner; this.quantum = quantum;
        this.holder = holder; this.mayBlock = mayBlock; this.active = active;
    }

    /** Adds bytes; throws {@link LedgerFullException} when a new quantum cannot be admitted (the add is then undone). */
    public void add(long bytes) {
        if (!active || bytes <= 0) return;
        long next = added + bytes;
        long reserved = charge == null ? 0 : charge.bytes();
        if (next > reserved) {
            long need = ((next - reserved + quantum - 1) / quantum) * quantum;
            if (charge == null) charge = ledger.charge0(site, owner, need, holder, mayBlock, true);
            else ledger.grow(charge, need, mayBlock);
        }
        added = next;
    }

    /** Bytes added so far (the held quantity; the charge is this rounded up to quanta). */
    public long added() { return added; }

    /** The underlying charge, or null before the first add. */
    public Charge charge() { return charge; }

    @Override public void close() {
        if (charge != null) ledger.release(charge);
    }
}
