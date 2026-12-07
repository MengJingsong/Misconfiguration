/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 43 (B3a job, amendments A6-A7). Not upstream code.
 * Mapper: emits markcap.n records (IntWritable(0), BytesWritable(new byte[markcap.vlen])) in cleanup().
 * Reducer: pause A; MarkableIterator.mark(); iterate (c1); pause B; reset(); pause C; iterate (c2); write c1*1e6+c2.
 * A7 additions (instrument only, BackupStore behaviour unchanged): maxMemory/GC names printed; heap used after
 * System.gc() printed at each pause (informative); BackupStore DEBUG lines "No space available" (BackupStore.java:612)
 * and reserve/unreserve counts captured to stderr while the per-record DEBUG lines are kept out of syslog.
 * Usage: yarn jar markcap.jar MarkCap -D... <in> <out>
 */
import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Enumeration;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.MarkableIterator;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;
import org.apache.log4j.Appender;
import org.apache.log4j.AppenderSkeleton;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.apache.log4j.spi.Filter;
import org.apache.log4j.spi.LoggingEvent;

public class MarkCap extends Configured implements Tool {

  public static class MCMapper extends Mapper<LongWritable, Text, IntWritable, BytesWritable> {
    @Override
    protected void map(LongWritable k, Text v, Context ctx) { }

    @Override
    protected void cleanup(Context ctx) throws IOException, InterruptedException {
      int n = ctx.getConfiguration().getInt("markcap.n", 0);
      int vlen = ctx.getConfiguration().getInt("markcap.vlen", 0);
      IntWritable key = new IntWritable(0);
      BytesWritable val = new BytesWritable(new byte[vlen]);
      for (int i = 0; i < n; i++) ctx.write(key, val);
    }
  }

  static final String BS_LOGGER = "org.apache.hadoop.mapred.BackupStore";

  static class Capture extends AppenderSkeleton {
    long reserving, unreserving, noSpace;
    @Override protected void append(LoggingEvent e) {
      String m = String.valueOf(e.getMessage());
      if (m.startsWith("No space available")) {
        noSpace++;
        System.err.println("MARKCAP-DBG611 " + m + " t=" + System.currentTimeMillis());
        System.err.flush();
      } else if (m.startsWith("Reserving:")) {
        reserving++;
      } else if (m.startsWith("Unreserving:")) {
        unreserving++;
      }
    }
    @Override public void close() { }
    @Override public boolean requiresLayout() { return false; }
  }

  public static class MCReducer extends Reducer<IntWritable, BytesWritable, IntWritable, LongWritable> {
    private final Capture cap = new Capture();

    @Override
    protected void setup(Context ctx) {
      StringBuilder gcs = new StringBuilder();
      for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) gcs.append(b.getName()).append('|');
      System.err.println("MARKCAP-INSTR maxMemory=" + Runtime.getRuntime().maxMemory() + " gc=" + gcs
          + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments()
          + " percent=" + ctx.getConfiguration().get("mapreduce.reduce.markreset.buffer.percent")
          + " size=" + ctx.getConfiguration().get("mapreduce.reduce.markreset.buffer.size"));
      Logger bs = Logger.getLogger(BS_LOGGER);
      bs.setLevel(Level.DEBUG);
      bs.addAppender(cap);
      int nf = 0;
      Enumeration<?> apps = Logger.getRootLogger().getAllAppenders();
      while (apps.hasMoreElements()) {
        ((Appender) apps.nextElement()).addFilter(new Filter() {
          @Override public int decide(LoggingEvent e) {
            return (BS_LOGGER.equals(e.getLoggerName()) && e.getLevel() == Level.DEBUG) ? DENY : NEUTRAL;
          }
        });
        nf++;
      }
      System.err.println("MARKCAP-INSTR debugCapture installed; root appenders filtered=" + nf);
      System.err.flush();
    }

    private void pause(Context ctx, String tag) throws InterruptedException {
      System.gc(); System.gc();
      long used = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
      System.err.println("MARKCAP-HEAP-" + tag + " used=" + used + " t=" + System.currentTimeMillis());
      System.err.println("MARKCAP-PAUSE-" + tag + " t=" + System.currentTimeMillis());
      System.err.flush();
      long ms = ctx.getConfiguration().getLong("markcap.pause.ms", 60000L);
      long end = System.currentTimeMillis() + ms;
      while (System.currentTimeMillis() < end) {
        Thread.sleep(Math.min(5000L, Math.max(1L, end - System.currentTimeMillis())));
        ctx.progress();
      }
      System.err.println("MARKCAP-PAUSE-END-" + tag + " t=" + System.currentTimeMillis());
      System.err.flush();
    }

    @Override
    protected void reduce(IntWritable key, Iterable<BytesWritable> values, Context ctx)
        throws IOException, InterruptedException {
      pause(ctx, "A");
      MarkableIterator<BytesWritable> it = new MarkableIterator<BytesWritable>(values.iterator());
      it.mark();
      long c1 = 0, c2 = 0;
      while (it.hasNext()) { it.next(); c1++; }
      pause(ctx, "B");
      it.reset();
      pause(ctx, "C");
      while (it.hasNext()) { it.next(); c2++; }
      System.err.println("MARKCAP-RESULT c1=" + c1 + " c2=" + c2 + " dbgNoSpace=" + cap.noSpace
          + " dbgReserving=" + cap.reserving + " dbgUnreserving=" + cap.unreserving
          + " t=" + System.currentTimeMillis());
      System.err.flush();
      ctx.write(key, new LongWritable(c1 * 1000000L + c2));
    }
  }

  @Override
  public int run(String[] args) throws Exception {
    Configuration conf = getConf();
    Job job = Job.getInstance(conf, "MarkCap-" + conf.get("markcap.label", ""));
    job.setJarByClass(MarkCap.class);
    job.setMapperClass(MCMapper.class);
    job.setReducerClass(MCReducer.class);
    job.setMapOutputKeyClass(IntWritable.class);
    job.setMapOutputValueClass(BytesWritable.class);
    job.setOutputKeyClass(IntWritable.class);
    job.setOutputValueClass(LongWritable.class);
    job.setNumReduceTasks(1);
    FileInputFormat.addInputPath(job, new Path(args[0]));
    FileOutputFormat.setOutputPath(job, new Path(args[1]));
    return job.waitForCompletion(true) ? 0 : 1;
  }

  public static void main(String[] args) throws Exception {
    System.exit(ToolRunner.run(new Configuration(), new MarkCap(), args));
  }
}
