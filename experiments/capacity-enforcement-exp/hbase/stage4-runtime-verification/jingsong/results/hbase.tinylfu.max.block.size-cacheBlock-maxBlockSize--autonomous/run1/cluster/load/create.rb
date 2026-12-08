create 'capt',       {NAME=>'f', BLOCKSIZE=>'65536', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>'true'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 'capt_small', {NAME=>'f', BLOCKSIZE=>'65536', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>'true'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe 'capt'
describe 'capt_small'
exit
