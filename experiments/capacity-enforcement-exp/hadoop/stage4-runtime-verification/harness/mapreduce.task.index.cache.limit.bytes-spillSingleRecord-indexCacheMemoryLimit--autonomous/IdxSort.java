/*
 * Stage-4 cluster tier (B3 + amendment A6 of 2026-11-29) for Jingsong order 45.
 * The job of examples Sort (Sort.java:136-142: identity Mapper and Reducer, SequenceFileInputFormat,
 * SequenceFileOutputFormat, BytesWritable key/value, HashPartitioner, -r reduces) with one change:
 * the identity mapper's cleanup() -- called after the last map() and before the map output
 * collector is flushed (MapTask.runNewMapper: mapper.run then output.close) -- prints a marker
 * and sleeps idxcap.pause.sec seconds, so the collect phase can be sampled after the last spill.
 */
package idxcap;

import java.io.IOException;

import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.input.SequenceFileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.SequenceFileOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

public class IdxSort extends Configured implements Tool {

  public static class PauseIdentityMapper
      extends Mapper<BytesWritable, BytesWritable, BytesWritable, BytesWritable> {
    private long records;

    @Override
    protected void map(BytesWritable key, BytesWritable value, Context context)
        throws IOException, InterruptedException {
      records++;
      context.write(key, value);
    }

    @Override
    protected void cleanup(Context context) throws IOException, InterruptedException {
      int sec = context.getConfiguration().getInt("idxcap.pause.sec", 30);
      System.err.println("IDXCAP-PAUSE-BEGIN " + System.currentTimeMillis() + " records=" + records
          + " limit=" + context.getConfiguration().get("mapreduce.task.index.cache.limit.bytes")
          + " reduces=" + context.getNumReduceTasks()
          + " maxMemory=" + Runtime.getRuntime().maxMemory());
      System.err.flush();
      for (int i = 0; i < sec; i++) {
        Thread.sleep(1000);
        context.progress();
      }
      System.err.println("IDXCAP-PAUSE-END " + System.currentTimeMillis());
      System.err.flush();
    }
  }

  @Override
  public int run(String[] args) throws Exception {
    int reduces = Integer.parseInt(args[0]);
    Job job = Job.getInstance(getConf());
    job.setJobName("idxsort");
    job.setJarByClass(IdxSort.class);
    job.setMapperClass(PauseIdentityMapper.class);
    job.setReducerClass(Reducer.class);
    job.setNumReduceTasks(reduces);
    job.setInputFormatClass(SequenceFileInputFormat.class);
    job.setOutputFormatClass(SequenceFileOutputFormat.class);
    job.setOutputKeyClass(BytesWritable.class);
    job.setOutputValueClass(BytesWritable.class);
    FileInputFormat.setInputPaths(job, new Path(args[1]));
    FileOutputFormat.setOutputPath(job, new Path(args[2]));
    System.out.println("IDXCAP-SUBMIT reduces=" + reduces + " in=" + args[1] + " out=" + args[2]
        + " limit=" + job.getConfiguration().get("mapreduce.task.index.cache.limit.bytes"));
    job.submit();
    System.out.println("IDXCAP-JOBID " + job.getJobID());
    return job.waitForCompletion(true) ? 0 : 1;
  }

  public static void main(String[] args) throws Exception {
    System.exit(ToolRunner.run(new IdxSort(), args));
  }
}
