create 'TestTable', {NAME => 'info0'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
alter 'TestTable', METHOD => 'table_att', 'coprocessor' => 'file:///mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1/cp/slowflush.jar|capexp.SlowFlushObserver|1073741823|capexp.delay.ms=30000'
describe 'TestTable'
exit
