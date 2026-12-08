// U12 arm ST / I1-CS (case file §2.5): the stock MapReduce client. Per job: SleepJob.createJob(1, 0, 1, 1, 1, 1) from
// hadoop-mapreduce-client-jobclient-3.4.2-tests.jar, N existing empty files as distributed-cache files, job.submit()
// (JobSubmitter -> YARNRunner -> MRApps.setupDistributedCache puts every file into the AM ContainerLaunchContext).
// The files are set with Job.setCacheFiles(URI[]) (one conf write) instead of N calls of Job.addCacheFile(URI), whose
// string concatenation is quadratic in N (implementation note; the same mapreduce.job.cache.files value results).
// Usage: StockMrSubmit <cache root> <N> <max jobs> <staging dir> <flag file> <arm>
import java.io.File;
import java.net.URI;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.SleepJob;

public class StockMrSubmit {
  static void p(String s) { System.out.println(System.currentTimeMillis() + " " + s); System.out.flush(); }
  public static void main(String[] a) throws Exception {
    String root = a[0]; int n = Integer.parseInt(a[1]); int maxJobs = Integer.parseInt(a[2]);
    String staging = a[3]; File flag = new File(a[4]); String arm = a[5];
    URI[] uris = new URI[n];
    for (int i = 0; i < n; i++) uris[i] = new URI(String.format("file://%s/d%02d/f%06d", root, i / 10000, i));
    int accepted = 0; String end = "count";
    for (int j = 1; j <= maxJobs; j++) {
      if (flag.exists()) { end = "flag"; p("ENDPOINT flag before job=" + j); break; }
      long ts = System.currentTimeMillis();
      try {
        Configuration conf = new Configuration();
        conf.set("mapreduce.framework.name", "yarn");
        conf.set("yarn.app.mapreduce.am.staging-dir", staging);
        conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
        conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
        conf.setLong("yarn.client.application-client-protocol.poll-timeout-ms", 120000);
        SleepJob sj = new SleepJob();
        sj.setConf(conf);
        Job job = sj.createJob(1, 0, 1, 1, 1, 1, "u12-" + arm + "-mr-" + j);
        job.setCacheFiles(uris);
        job.submit();
        long te = System.currentTimeMillis();
        accepted++;
        p("job=" + j + " id=" + job.getJobID() + " files=" + n + " t_start=" + ts + " t_end=" + te + " submit_ms=" + (te - ts)
            + " outcome=accepted accepted=" + accepted);
      } catch (Throwable t) {
        long te = System.currentTimeMillis();
        String msg = String.valueOf(t).replace('\n', ' ');
        if (msg.length() > 400) msg = msg.substring(0, 400);
        p("job=" + j + " t_start=" + ts + " t_end=" + te + " outcome=ERR " + msg);
        boolean oom = false;
        for (Throwable c = t; c != null; c = c.getCause()) if (String.valueOf(c).contains("OutOfMemoryError")) oom = true;
        if (oom) { end = "oom"; p("ENDPOINT oom job=" + j + " accepted_before=" + accepted); break; }
        Thread.sleep(3000);
        if (flag.exists()) { end = "flag"; p("ENDPOINT flag after job=" + j); break; }
      }
    }
    p("DONE end=" + end + " accepted=" + accepted);
    System.exit(0);
  }
}
