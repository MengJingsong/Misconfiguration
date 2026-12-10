// A17 U15 known-answer heap for hprofhist.py: holds exactly 7 x byte[1,048,576], 3 x byte[70,000], 2 x byte[65,000].
// usage: java KA <seconds>  (dump it with jcmd <pid> GC.heap_dump <file> while it sleeps)
public class KA {
    static byte[][] big = new byte[7][], p70 = new byte[3][], p65 = new byte[2][];
    public static void main(String[] a) throws Exception {
        for (int i = 0; i < 7; i++) big[i] = new byte[1048576];
        for (int i = 0; i < 3; i++) p70[i] = new byte[70000];
        for (int i = 0; i < 2; i++) p65[i] = new byte[65000];
        System.out.println("ready"); System.out.flush();
        Thread.sleep(Long.parseLong(a[0]) * 1000);
    }
}
