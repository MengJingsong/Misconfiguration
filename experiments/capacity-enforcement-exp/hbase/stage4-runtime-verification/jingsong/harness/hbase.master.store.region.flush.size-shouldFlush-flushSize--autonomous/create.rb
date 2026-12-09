# Order 57 cluster tier: tables + warm-up (discarded; small metadata) before the baseline.
create 'capt', 'f'
create 'warm', 'f'
2.times do |i|
  alter 'warm', METADATA => { 'pad' => ('w' + i.to_s) * 512 }
end
puts "CREATE-DONE #{Time.now.to_f}"
exit
