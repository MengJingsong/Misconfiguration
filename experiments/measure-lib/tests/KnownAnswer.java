// Known-answer target for measure-lib (tests/known_answer.py). Holds exactly known amounts of memory.
//   java KnownAnswer <dir> <K> <S> <D> <U> <port>
// Phase 0: prints "PHASE0", waits for <dir>/go.
// Phase 1: K Marker objects each with a byte[S] (heap), one direct ByteBuffer of D bytes (BufferPool + NMT),
//          U bytes from Unsafe.allocateMemory, all pages touched (NMT only, like shaded Netty no-cleaner buffers);
//          a churn thread keeps allocating short-lived garbage (TLAB/eden noise); after 2 s opens a ServerSocket on
//          <port> and prints "LISTENING". Prints "PHASE1", waits for <dir>/exit, then exits 0.
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.util.*;

public class KnownAnswer {
    static final class Marker { final byte[] b; Marker(int s) { b = new byte[s]; } }
    static volatile Object sink;

    static void waitFor(Path p) throws InterruptedException { while (!Files.exists(p)) Thread.sleep(100); }

    public static void main(String[] a) throws Exception {
        Path dir = Paths.get(a[0]);
        int k = Integer.parseInt(a[1]), s = Integer.parseInt(a[2]);
        int d = Integer.parseInt(a[3]); long u = Long.parseLong(a[4]); int port = Integer.parseInt(a[5]);
        System.out.println("PHASE0"); System.out.flush();
        waitFor(dir.resolve("go"));
        List<Marker> held = new ArrayList<Marker>(k);
        for (int i = 0; i < k; i++) { Marker m = new Marker(s); m.b[s - 1] = 1; held.add(m); }
        ByteBuffer bb = ByteBuffer.allocateDirect(d);
        for (int i = 0; i < d; i += 4096) bb.put(i, (byte) 1);
        Field f = sun.misc.Unsafe.class.getDeclaredField("theUnsafe"); f.setAccessible(true);
        sun.misc.Unsafe un = (sun.misc.Unsafe) f.get(null);
        long addr = un.allocateMemory(u); un.setMemory(addr, u, (byte) 1);
        Thread churn = new Thread(() -> { while (true) { sink = new byte[1024]; } });
        churn.setDaemon(true); churn.start();
        Thread.sleep(2000);
        java.net.ServerSocket ss = new java.net.ServerSocket(port);
        System.out.println("LISTENING " + port); System.out.flush();
        System.gc();
        System.out.println("SELF used-after-System.gc " + java.lang.management.ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
        System.out.println("PHASE1"); System.out.flush();
        waitFor(dir.resolve("exit"));
        sink = held; sink = bb; ss.close(); un.freeMemory(addr);
        System.exit(0);
    }
}
