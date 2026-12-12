package a18.ledger;

/** Actions D14 takes on its victim (§2.5 step 4). Implemented by the hook (e.g. clear OP_READ; closeConnection). */
public interface OwnerControl {
    /** Pause the owner (Hadoop IPC: clear OP_READ on its key in the Reader [A17]). */
    void pause();
    /** Close the owner; closing releases its charges (the hook's close path calls {@link Ledger#release}). */
    void close();
    /** Undo {@link #pause()} if the victim is not closed at the 5 s check (IMPL-NOTES choice). */
    void resume();
}
