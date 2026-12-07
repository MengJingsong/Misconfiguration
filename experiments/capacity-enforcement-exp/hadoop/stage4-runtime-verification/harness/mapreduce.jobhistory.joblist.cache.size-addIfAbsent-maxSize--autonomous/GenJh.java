import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.mapreduce.v2.api.records.JobId;
import org.apache.hadoop.mapreduce.v2.jobhistory.FileNameIndexUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobHistoryUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobIndexInfo;
import org.apache.hadoop.mapreduce.v2.util.MRBuilderUtils;

/**
 * Order 56 stage-4 generator (case file B3c + A6, 2026-12-03).
 * Usage: GenJh <mode done|intermediate> <firstSeq> <count> <user>
 * Writes zero-byte <done file name>.jhist and job_..._conf.xml per job.
 */
public class GenJh {
  static final long TS = 1764720000000L;
  static final String BASE = "/tmp/hadoop-yarn/staging/history/";

  static String pad(String s) {
    StringBuilder sb = new StringBuilder(s);
    while (sb.length() < 50) sb.append('x');
    return sb.toString();
  }

  public static void main(String[] a) throws Exception {
    final String mode = a[0];
    final int first = Integer.parseInt(a[1]);
    final int count = Integer.parseInt(a[2]);
    final String user = a[3];
    final long now = System.currentTimeMillis();
    final long finish = now - 60000L, submit = now - 120000L;
    final FileSystem fs = FileSystem.get(new Configuration());
    final AtomicLong done = new AtomicLong(), errors = new AtomicLong();
    ExecutorService ex = Executors.newFixedThreadPool(8);
    long t0 = System.currentTimeMillis();
    for (int k = 0; k < count; k++) {
      final int seq = first + k;
      ex.execute(new Runnable() {
        public void run() {
          try {
            JobId jobId = MRBuilderUtils.newJobId(TS, 1, seq);
            JobIndexInfo ji = new JobIndexInfo(submit, finish, user, pad("synthetic-" + seq), jobId, 10, 1,
                "SUCCEEDED", "default");
            String dir;
            if ("done".equals(mode)) {
              dir = BASE + "done/" + JobHistoryUtils.historyLogSubdirectory(jobId,
                  JobHistoryUtils.timestampDirectoryComponent(finish), "%09d");
            } else {
              dir = BASE + "done_intermediate/" + user + "/";
            }
            fs.create(new Path(dir + FileNameIndexUtils.getDoneFileName(ji))).close();
            fs.create(new Path(dir + JobHistoryUtils.getIntermediateConfFileName(jobId))).close();
            long d = done.incrementAndGet();
            if (d % 10000 == 0) System.out.println("GENJH progress " + d + " at " + (System.currentTimeMillis() - t0Holder[0]) + " ms");
          } catch (Exception e) {
            if (errors.incrementAndGet() <= 5) e.printStackTrace();
          }
        }
      });
    }
    t0Holder[0] = t0;
    ex.shutdown();
    ex.awaitTermination(2, TimeUnit.HOURS);
    System.out.println("GENJH mode=" + mode + " first=" + first + " count=" + count + " written=" + done.get()
        + " errors=" + errors.get() + " finish=" + finish + " dateDir=" + JobHistoryUtils.timestampDirectoryComponent(finish)
        + " ms=" + (System.currentTimeMillis() - t0));
    fs.close();
  }

  static final long[] t0Holder = new long[] {System.currentTimeMillis()};
}
