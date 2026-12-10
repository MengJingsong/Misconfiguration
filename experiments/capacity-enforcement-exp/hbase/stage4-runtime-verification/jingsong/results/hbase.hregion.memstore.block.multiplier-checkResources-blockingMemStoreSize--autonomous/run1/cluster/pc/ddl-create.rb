puts status
create 'blk', {NAME => 'f', VERSIONS => 1}, MEMSTORE_FLUSHSIZE => '4194304', SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
create 'wu', {NAME => 'f', VERSIONS => 1}, SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'
describe 'blk'
puts "CREATE-DONE"
exit
