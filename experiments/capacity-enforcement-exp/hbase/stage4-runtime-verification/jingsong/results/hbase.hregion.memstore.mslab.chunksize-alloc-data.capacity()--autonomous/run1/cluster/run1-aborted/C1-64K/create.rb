create 't0', {NAME=>'f'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 't1', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'1073741824', SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 't2', {NAME=>'f'}, {MEMSTORE_FLUSHSIZE=>'16777216', SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe 't1'
describe 't2'
exit
