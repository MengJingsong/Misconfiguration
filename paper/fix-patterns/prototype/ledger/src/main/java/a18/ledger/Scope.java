package a18.ledger;

/** A thread-local attribution scope (§2.6); close restores the previous owner. Use with try-with-resources. */
public final class Scope implements AutoCloseable {
    private final Owner prev;
    private boolean closed;

    Scope(Owner prev) { this.prev = prev; }

    @Override public void close() {
        if (closed) return;
        closed = true;
        if (prev == null) Ledger.CURRENT.remove(); else Ledger.CURRENT.set(prev);
    }
}
