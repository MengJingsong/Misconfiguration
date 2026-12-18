// A11 B10 known answer for hprof-histo.py: holds exactly 300 byte[125000] and 7 byte[124999] (near miss), then waits
// for a heap dump (taken with jcmd GC.heap_dump, live objects). Expected: "byte[125000] count 300".
public class KAHprof {
    static final java.util.List<byte[]> HELD = new java.util.ArrayList<>();
    public static void main(String[] a) throws Exception {
        for (int i = 0; i < 300; i++) HELD.add(new byte[125000]);
        for (int i = 0; i < 7; i++) HELD.add(new byte[124999]);
        for (int i = 0; i < 2000; i++) { byte[] g = new byte[125000]; g[0] = 1; }   // garbage, collected by the live dump
        System.out.println("READY " + HELD.size());
        Thread.sleep(Long.parseLong(a[0]));
    }
}
