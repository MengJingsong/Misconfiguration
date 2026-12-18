// Known-answer fixture for hprofstacks.py (U8 A11): a thread whose stack holds a method named toJSONString in a class
// named KaHprof$VectorType, plus a main thread in KaHprof.main; dumped with jcmd GC.heap_dump by ka-hprof.sh.
public class KaHprof {
    static class VectorType { static void toJSONString() throws Exception { Thread.sleep(600000); } }
    public static void main(String[] a) throws Exception {
        Thread t = new Thread(() -> { try { VectorType.toJSONString(); } catch (Exception e) {} }, "Native-Transport-Requests-1");
        t.setDaemon(true); t.start(); Thread.sleep(600000);
    }
}
