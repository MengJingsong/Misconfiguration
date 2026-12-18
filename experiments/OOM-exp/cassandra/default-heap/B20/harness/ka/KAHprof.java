// A11 B20 known-answer heap: holds exactly 20 x byte[7340032] and 5 x byte[1048576], one System.gc() (a Full GC under
// G1, so -Xlog:classhisto*=trace prints a histogram), then asks for byte[400 MiB] at -Xmx256m -> "Java heap space".
import java.util.ArrayList;
public class KAHprof {
    static ArrayList<byte[]> keep = new ArrayList<>();
    public static void main(String[] a) throws Exception {
        for (int i = 0; i < 20; i++) { byte[] b = new byte[7340032]; b[i] = 1; keep.add(b); }
        for (int i = 0; i < 5; i++) keep.add(new byte[1048576]);
        System.gc();
        System.out.println("held " + keep.size());
        byte[] big = new byte[400 << 20];
        System.out.println("unexpected " + big.length);
    }
}
