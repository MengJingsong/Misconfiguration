// A17 U18 (2026-12-10) known answer for hprofhist.py / hprof_oome_thread.py: holds exactly 3 byte[104857600] (100 MiB)
// in a static list, then thread 'kat-trigger' asks for one byte[419430400] (400 MiB) in a 512 MiB heap -> Java heap space.
import java.util.ArrayList;
public class KAHprof {
    static final ArrayList<byte[]> HELD = new ArrayList<>();
    static void trigger() { byte[] b = new byte[419430400]; System.out.println(b.length); }
    public static void main(String[] a) throws Exception {
        for (int i = 0; i < 3; i++) HELD.add(new byte[104857600]);
        Thread t = new Thread(KAHprof::trigger, "kat-trigger"); t.start(); t.join();
        System.out.println("held " + HELD.size());
    }
}
