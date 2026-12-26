'use strict';
(async()=>{
const chart=document.getElementById('chart'),desc=document.getElementById('metric-description'),hashes=document.getElementById('hashes');
const metrics={swap_logged_mean_cu:['Mean logged swap compute units (including log calls).','CU'],swap_nolog_mean_cu:['Mean swap compute units after subtracting recorded log costs; not total execution cost.','CU'],elf_bytes:['Compiled ELF file size in bytes; lower is better.','B'],init_cu:['Initialization compute units; lower is better.','CU']};
const labels={crust_optimized:'Crust · optimized',crust_baseline_646:'Crust · baseline',rattle_35110d3c:'Rattle',pinocchio:'Pinocchio',native_rust:'Native Rust',anchor:'Anchor'};
const node=(tag,s)=>{let el=document.createElement(tag);el.textContent=s;return el};
try{
 const res=await fetch('/amm-arena-data.json');if(!res.ok)throw Error('receipt unavailable');const data=await res.json();
 if(data.schema!=='crust/arena-display/v1'||data.lanes.length!==6||data.lanes.some(x=>!labels[x.id]||Object.keys(metrics).some(k=>!Number.isFinite(x[k])||x[k]<=0)))throw Error('invalid receipt');
 function draw(k){desc.textContent=metrics[k][0]+' Lower is better.';chart.replaceChildren();const max=Math.max(...data.lanes.map(x=>x[k]));for(const x of [...data.lanes].sort((a,b)=>a[k]-b[k])){const row=node('div','');row.className='row'+(x.id==='crust_optimized'?' crust':'');const label=node('div','');label.className='label';label.append(node('b',labels[x.id]),node('strong',x[k].toLocaleString('en-US',{maximumFractionDigits:2,minimumFractionDigits:k.includes('mean')?2:0})+' '+metrics[k][1]));const track=node('div','');track.className='track';track.setAttribute('aria-hidden','true');const bar=node('span','');bar.style.width=(100*x[k]/max)+'%';track.append(bar);row.append(label,track,node('small',x.id==='anchor'?'105 corpus outcomes · 101/105 error codes · 2 ABI differences':x.corpus_passed+'/'+x.corpus_total+' corpus · '+x.fixtures_passed+'/'+x.fixtures_total+' boundary fixtures'));chart.append(row);}}
 for(const x of data.lanes){const p=node('p','');p.append(node('b',labels[x.id]+' '),node('code',x.elf_sha256));hashes.append(p);}
 document.querySelectorAll('button[data-metric]').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('button[data-metric]').forEach(a=>a.setAttribute('aria-pressed',String(a===b)));draw(b.dataset.metric)}));draw('swap_logged_mean_cu');
}catch(e){chart.textContent='Pinned receipt unavailable. Read the original JSON on GitHub; no fabricated results are shown.';}
})();
