if exists('IMF')
  disable 'IMF'
  drop 'IMF'
end
create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.02'}}
describe 'IMF'
exit
