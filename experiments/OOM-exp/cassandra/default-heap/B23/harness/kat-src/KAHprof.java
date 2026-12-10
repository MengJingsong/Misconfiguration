// B23 A17 known-answer heap dump for hprofhist.py: holds exactly 1,000 StorageProxy$7 stand-ins, each with byte[64016] + byte[64150]
// (2,000 arrays in the 64,000-64,500 B bucket, 2 x 1,000 x (payload + 16 B) = 122.3 MiB), then requests byte[1500000000] -> heap OOM at -Xmx512m.
public class KAHprof {
    static final java.util.List<Object> HOLD = new java.util.ArrayList<>();
    public static void main(String[] a) {
        for (int i = 0; i < 1000; i++) HOLD.add(new org.apache.cassandra.service.StorageProxy$7(64016, 64150));
        HOLD.add(new byte[1500000000]);
    }
}
