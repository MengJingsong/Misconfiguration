package a18.ledger;

import java.util.concurrent.atomic.LongAdder;

/**
 * An attribution key (§2.6). Owners live in the ledger's ConcurrentHashMap; one is removed when it holds
 * nothing and is closed (§2.2). Per-owner held bytes are a LongAdder, for attribution only.
 */
public final class Owner {
    public enum Kind { CONN, CLIENT_IP, JOB, CONTAINER, USER_TABLE, SYSTEM, OTHER }

    public final Kind kind;
    public final String id;
    final String key;
    /** Creation order; D14 ties go to the oldest (lowest seq). */
    final long seq;
    final LongAdder held = new LongAdder();
    final Ledger ledger;
    volatile boolean closed;
    volatile OwnerControl control;

    Owner(Ledger ledger, Kind kind, String id, long seq) {
        this.ledger = ledger;
        this.kind = kind;
        this.id = Output.clean(id);
        this.key = kind + ":" + this.id;
        this.seq = seq;
    }

    /** Bytes currently attributed to this owner. */
    public long held() { return held.sum(); }

    public boolean isClosed() { return closed; }

    /** Installs the pause/close actions D14 uses on this owner (e.g. the Hadoop IPC connection). */
    public Owner setControl(OwnerControl c) { this.control = c; return this; }

    /** Marks the owner closed (e.g. its connection closed); it is removed once it holds nothing. */
    public void close() {
        closed = true;
        if (ledger != null) ledger.maybeRemove(this);
    }

    @Override public String toString() { return key; }
}
