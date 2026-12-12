package a18.ledger;

import java.io.BufferedWriter;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;

/**
 * Log files (§2.1 "Logging"):
 * <ul>
 * <li>{@code ledger.log}: one line per event, {@code epoch site owner bytes used budget mode action}; refusals have
 *     action REFUSE; D14 victim actions PAUSE / CLOSE / RESUME; RECLAIM, GC_ASSIST, DIAG_DUMP lines likewise.</li>
 * <li>{@code ledger.csv}: one row every 500 ms ({@link Snapshot#CSV_HEADER}).</li>
 * <li>{@code ledger-recount.log}: {@code epoch site held recount diff} per {@link Ledger#recount} call.</li>
 * </ul>
 * Writes are buffered and flushed with each CSV row and at shutdown.
 */
final class Output {
    final File dir;
    private final Writer log, csv, recount;

    Output(String dirName) throws IOException {
        dir = new File(dirName);
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create " + dir);
        log = open("ledger.log");
        csv = open("ledger.csv");
        recount = open("ledger-recount.log");
        synchronized (csv) { csv.write(Snapshot.CSV_HEADER + "\n"); csv.flush(); }
    }

    private Writer open(String name) throws IOException {
        return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(new File(dir, name), true),
                StandardCharsets.UTF_8), 1 << 16);
    }

    void event(String site, String owner, long bytes, long used, long budget, Mode mode, String action) {
        String line = epoch(System.currentTimeMillis()) + " " + site + " " + owner + " " + bytes + " " + used + " "
                + budget + " " + mode + " " + action + "\n";
        write(log, line);
    }

    void recount(String site, long held, long rc) {
        write(recount, epoch(System.currentTimeMillis()) + " " + site + " " + held + " " + rc + " " + (held - rc) + "\n");
    }

    void csvRow(String row) {
        write(csv, row + "\n");
        flush();
    }

    void flush() {
        flush(log); flush(csv); flush(recount);
    }

    private static void write(Writer w, String s) {
        synchronized (w) { try { w.write(s); } catch (IOException e) { /* logging must not fail the daemon */ } }
    }

    private static void flush(Writer w) {
        synchronized (w) { try { w.flush(); } catch (IOException e) { /* ignore */ } }
    }

    /** Unix epoch seconds with millisecond decimals, e.g. 1765500000.123. */
    static String epoch(long ms) {
        long s = ms / 1000, r = ms % 1000;
        return s + "." + (r < 10 ? "00" : r < 100 ? "0" : "") + r;
    }

    /** Field-safe name: no whitespace, commas, semicolons or '='. */
    static String clean(String s) {
        if (s == null || s.isEmpty()) return "-";
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            b.append(Character.isWhitespace(c) || c == ',' || c == ';' || c == '=' ? '_' : c);
        }
        return b.toString();
    }
}
