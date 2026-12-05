import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.*;
import org.apache.hadoop.mapreduce.lib.output.NullOutputFormat;
import org.apache.hadoop.util.*;

public class LogSpam extends Configured implements Tool {
  public static class M extends Mapper<LongWritable, Text, NullWritable, NullWritable> {
    private static final org.slf4j.Logger LOG = org.slf4j.LoggerFactory.getLogger("LogSpam");
    @Override protected void setup(Context c) throws java.io.IOException, InterruptedException {
      int n = c.getConfiguration().getInt("logspam.events", 200000);
      int m = c.getConfiguration().getInt("logspam.msgbytes", 54);
      int sleep = c.getConfiguration().getInt("logspam.sleep.sec", 0);
      StringBuilder pad = new StringBuilder(); for (int i = 8; i < m; i++) pad.append('x');
      for (int i = 0; i < n; i++) LOG.info(String.format("%08d", i) + pad);
      LOG.info("LOGSPAM-END");
      Thread.sleep(sleep * 1000L);
    }
  }
  public int run(String[] a) throws Exception {
    Job j = Job.getInstance(getConf(), "logspam");
    j.setJarByClass(LogSpam.class); j.setMapperClass(M.class); j.setNumReduceTasks(0);
    j.setInputFormatClass(TextInputFormat.class); FileInputFormat.addInputPath(j, new Path(a[0]));
    j.setOutputFormatClass(NullOutputFormat.class);
    j.setOutputKeyClass(NullWritable.class); j.setOutputValueClass(NullWritable.class);
    return j.waitForCompletion(true) ? 0 : 1;
  }
  public static void main(String[] a) throws Exception { System.exit(ToolRunner.run(new LogSpam(), a)); }
}
