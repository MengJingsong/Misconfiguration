#!/bin/bash
# Summarise cluster-tier samplers. Run on the node after cluster.sh. Prints one line per S run and per H run.
OBS=/mydata/jingsong-cass-s4/o212-r2/obs
for R in off 1M 10M 100M 2G PC; do
  f=$OBS/S-$R.txt; [ -f $f ] || continue
  s=$(awk '/REWRITE_START/{print $2}' $OBS/S-$R-window.txt); e=$(awk '/REWRITE_END/{print $2}' $OBS/S-$R-window.txt)
  awk -v s=$s -v e=$e -v R=$R '
    /^#/ {next}
    { t=$1; ca=$3; d=$4+$5; rss=$6; sub("rss=","",rss); cur=$7; sub("cur=","",cur); fd=0; ff=0
      for(i=8;i<=NF;i++){ split($i,kv,"="); if(kv[1]=="file_dirty")fd=kv[2]; if(kv[1]=="file")ff=kv[2] } }
    t<s && t>=s-60000 { bd[nb]=d; bc[nb]=ca; bcur[nb]=cur; nb++ }
    t>=s && t<=e+60000 { if(d>pd)pd=d; if(fd>pfd)pfd=fd }
    t>=s && t<=e { if(ca>pc)pc=ca; if(rss>pr)pr=rss; if(cur>pcur)pcur=cur; if(ff>pff)pff=ff }
    END { asort(bd); asort(bc); asort(bcur); m=int(nb/2)+1
      printf "S %-4s dur_s=%.1f base_dirty_MiB=%.1f dirty_rise_MiB=%.1f scope_file_dirty_peak_MiB=%.1f cached_rise_MiB=%.1f rss_peak_MiB=%.0f memcur_base_MiB=%.0f memcur_peak_MiB=%.0f scope_file_peak_MiB=%.0f n=%d\n",
        R,(e-s)/1000,bd[m]/1024,(pd-bd[m])/1024,pfd/1048576,(pc-bc[m])/1024,pr/1024,bcur[m]/1048576,pcur/1048576,pff/1048576,nb }' $f
  awk -v s=$s -v e=$e '$1>=s-60000 && $1<=e { for(i=2;i<=NF;i++) if($i=="used"){u=$(i+1); sub("K,","",u); sub("K","",u); if(u+0>p)p=u+0} } END{printf "    heap_used_peak_MiB=%.0f\n", p/1024}' $OBS/S-$R-heap.txt
  echo "    strace: $(awk '/fdatasync|fsync/ && !/%/{printf "%s=%s ", $NF, $4}' $OBS/strace-S-$R.txt)"
  echo "    du before/after: $(awk 'NR==1{print $1}' $OBS/S-$R-before.txt) / $(awk 'NR==1{print $1}' $OBS/S-$R-after.txt)"
  echo "    Data.db after: $(grep -- '-Data.db' $OBS/S-$R-after.txt | grep -v '^-' | awk '{printf "RES=%s SIZE=%s ", $1, $3}') ; new sstable total: $(grep -E '^-' $OBS/S-$R-after.txt | awk '{s+=$5} END{print s}')"
  echo "    conf: $(cat $OBS/S-$R-conf.txt)"
done
for R in 1M 256M 1M-off; do
  f=$OBS/H-$R-hints.txt; [ -f $f ] || continue
  awk -v R=$R '/TOTAL/ { split($4,a,"="); split($5,b,"="); if(a[2]>pr)pr=a[2]; if(b[2]>ps)ps=b[2] }
       / F / { if($3>pf)pf=$3 }
       END { printf "H %-6s peak_total_RES_MiB=%.1f peak_total_size_MiB=%.1f peak_single_file_RES_MiB=%.1f\n", R, pr/1048576, ps/1048576, pf/1048576 }' $f
  echo "    final: $(awk '/\.hints$/ && !/^-/{r+=$1; s+=$3; n++; if($1>m)m=$1} END{printf "files=%d totalRES=%d totalSIZE=%d maxRES=%d", n, r, s, m}' $OBS/H-$R-final.txt)"
  echo "    conf: $(cat $OBS/H-$R-conf.txt); $(grep -E 'Total partitions|Total errors' $OBS/H-$R-stress.log | tr -s ' ' | tr '\n' ';')"
done
