if exists('IMF')
  disable 'IMF'
  drop 'IMF'
end
create 'IMF', {NAME => 'info0', IN_MEMORY_COMPACTION => 'NONE'}
describe 'IMF'
exit
