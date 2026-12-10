create 'i_64k', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '65536'}
create 'i_def', 'f'
create 'i_off', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}
describe 'i_64k'
describe 'i_def'
describe 'i_off'
exit
