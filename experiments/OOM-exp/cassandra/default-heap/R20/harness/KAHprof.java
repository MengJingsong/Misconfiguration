import java.util.LinkedList;
/** A17 R20 (new, 2026-12-10): known-answer heap for hprof-histo.py / hprof_oome_thread.py.
 * Holds exactly 200,000 Strings "line 1:<pos> no viable alternative at character '#'" (pos 100000..299999: 6 digits,
 * 52 chars, Latin-1 byte[52]) in one LinkedList (200,000 LinkedList$Node), then a thread named "kat-trigger" allocates
 * 32 MiB char[] arrays until java.lang.OutOfMemoryError: Java heap space (run with -Xmx256m -XX:+UseG1GC
 * -XX:G1HeapRegionSize=16m -XX:+HeapDumpOnOutOfMemoryError). */
public class KAHprof {
    static final LinkedList<String> MSGS = new LinkedList<>();
    static final LinkedList<char[]> BIG = new LinkedList<>();
    static void trigger() { while (true) BIG.add(new char[16 * 1024 * 1024]); }
    public static void main(String[] a) throws Exception {
        for (int p = 100000; p < 300000; p++) MSGS.add("line 1:" + p + " no viable alternative at character '#'");
        Thread t = new Thread(KAHprof::trigger, "kat-trigger");
        t.start(); t.join();
        System.out.println("held " + MSGS.size());
    }
}
