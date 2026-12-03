package s4;

import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.lib.aggregate.ValueAggregatorDescriptor;
import org.apache.hadoop.mapreduce.lib.aggregate.ValueAggregatorJob;

/** Case B3a driver. */
public class UniqDriver {
  @SuppressWarnings("unchecked")
  public static void main(String[] a) throws Exception {
    Class<? extends ValueAggregatorDescriptor>[] d =
        (Class<? extends ValueAggregatorDescriptor>[]) new Class[] {UniqDesc.class};
    Job j = ValueAggregatorJob.createValueAggregatorJob(a, d);
    j.setJarByClass(UniqDriver.class);
    System.exit(j.waitForCompletion(true) ? 0 : 1);
  }
}
