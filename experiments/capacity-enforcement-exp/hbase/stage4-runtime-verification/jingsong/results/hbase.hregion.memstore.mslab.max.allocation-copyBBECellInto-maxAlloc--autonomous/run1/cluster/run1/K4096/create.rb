create 't0', {NAME=>'info0', CONFIGURATION=>{'hbase.hregion.memstore.mslab.enabled'=>'false'}}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 'TestTable', {NAME=>'info0'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe 't0'
describe 'TestTable'
exit
