# Order 57 cluster tier workload (case B3c): N alters of 'capt', each with a 256 KiB table-metadata value.
n = (ENV['O57_ALTERS'] || '50').to_i
pad = 'x' * 262144
puts "ALTERS-BEGIN n=#{n} #{Time.now.to_f}"
n.times do |i|
  alter 'capt', METADATA => { 'pad' => (i.to_s + pad)[0, 262144] }
  puts "ALTER-DONE i=#{i} #{Time.now.to_f}"
end
puts "ALTERS-END n=#{n} #{Time.now.to_f}"
exit
