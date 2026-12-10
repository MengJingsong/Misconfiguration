create 't_256k', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '262144'}
create 't_1m', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '1048576'}
create 't_def', 'f'
create 't_off', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}
describe 't_256k'
describe 't_1m'
describe 't_def'
describe 't_off'
exit
