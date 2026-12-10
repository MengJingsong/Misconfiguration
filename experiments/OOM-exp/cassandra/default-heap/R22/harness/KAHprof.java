// R22 A17 known-answer heap dump for hprofhist.py: holds exactly 20 byte[12582912] (the 12 MiB blob bucket, >= 12,000,000 B)
// and 6 int[1500000] (the >= 1 M-element int[] bucket), then requests byte[1500000000] -> heap OOM at -Xmx512m, dump written.
public class KAHprof {
    static final java.util.List<Object> HOLD = new java.util.ArrayList<>();
    public static void main(String[] a) {
        for (int i = 0; i < 20; i++) HOLD.add(new byte[12582912]);
        for (int i = 0; i < 6; i++) HOLD.add(new int[1500000]);
        HOLD.add(new byte[1500000000]);
    }
}
