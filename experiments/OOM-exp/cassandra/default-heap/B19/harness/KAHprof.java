// Known-answer heap dump for hprofhist.py / hprof_oome_thread.py: holds exactly 12 byte[33554432] (the B19 "==D"
// bucket) and 5 byte[2097152], then requests one byte[1500000000] in kaAllocate() -> heap OOM at -Xmx512m.
public class KAHprof {
    static final java.util.List<byte[]> HOLD = new java.util.ArrayList<>();
    static void kaAllocate() { byte[] x = new byte[1500000000]; HOLD.add(x); }
    public static void main(String[] a) {
        for (int i = 0; i < 12; i++) HOLD.add(new byte[33554432]);
        for (int i = 0; i < 5; i++) HOLD.add(new byte[2097152]);
        kaAllocate();
    }
}
