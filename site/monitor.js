const fmt = n => n == null ? "—" : n.toLocaleString(undefined,{maximumFractionDigits:1});
const pct = n => n == null ? "—" : fmt(100*n)+"%";
const tile = (name,body,cls="") => '<article class="instrument '+cls+'"><h2>'+name+'</h2>'+body+'</article>';
const readout = (value,unit="") => '<div class="big">'+value+' <small>'+unit+'</small></div>';
const foot = text => '<div class="caption">'+text+'</div>';
const legend = '<div class="legend"><span>Baseline model</span><span>Observed model</span></div>';
const empty = '<div class="no-samples">No observations at this tick</div>';
function dial(ratio,label,color,arc=false){
  const path=arc?'M10 103a93 93 0 0 1 186 0':'M103 10a93 93 0 1 1 -.01 0';
  return '<svg class="'+(arc?'half':'ring')+'" role="img" aria-label="'+label+'" viewBox="0 0 206 '+(arc?115:206)+'"><path d="'+path+'" pathLength="100" class="track"/><path d="'+path+'" pathLength="100" style="stroke:'+color+'" stroke-dasharray="'+(100*(ratio??0))+' 101"/><text x="103" y="'+(arc?102:114)+'">'+label+'</text></svg>';
}
function plot(title,series,labels,area=false){
  const values=series.flat().filter(Number.isFinite);
  if(!values.length)return tile(title,empty);
  const max=Math.max(1,...values), upper=max<=1?1:Math.ceil(max/5)*5;
  const X=i=>36+298*i/Math.max(1,series[0].length-1),Y=v=>102-v*84/upper;
  let svg=[0,0.5,1].map(f=>'<path class="gridline" d="M36 '+Y(upper*f)+'H334"/><text x="31" y="'+(Y(upper*f)+4)+'" text-anchor="end">'+fmt(upper*f)+'</text>').join("");
  for(let j=0;j<2;j++){
    const points=series[j].map((v,i)=>v==null?null:[X(i),Y(v)]).filter(Boolean);
    if(!points.length)continue;
    const d=points.map(p=>p.join(",")).join(" ");
    if(area)svg+='<polygon fill="var(--series'+j+')" opacity=".27" points="'+points[0][0]+',102 '+d+' '+points.at(-1)[0]+',102"/>';
    svg+='<polyline fill="none" stroke="var(--series'+j+')" stroke-width="2" points="'+d+'"/>';
  }
  svg+='<text x="36" y="121">'+labels[0]+'</text><text x="334" y="121" text-anchor="end">'+labels[1]+'</text>';
  return tile(title,'<svg class="wave" viewBox="0 0 344 128" role="img" aria-label="'+title+'">'+svg+'</svg>'+legend,area?'wide':'');
}
export function monitor(row,index,traces){
  const e=row.events[index], d=e.detail;
  const windows=row.events.slice(0,index+1).filter(v=>v.detail.stage_pct!=null);
  const last=windows.at(-1)?.detail;
  const share=(last?.endpoints??0)/row.size;
  const failed=last?.failed_checks??[];
  const stage=new Set(windows.map(v=>v.detail.stage_pct)).size;
  const stages={immediate:1,canary:2,progressive:5}[row.strategy];
  const samples=traces[[row.seed,e.kind==="recovered"?"none":row.fault,e.seq,Math.min(40,d.endpoints??0)].join("/")]??[];
  const series=k=>[0,1].map(j=>samples.map(s=>s[j][k]));
  const latency=series(0), cpu=series(1);
  const ranks=["Rank 1","Rank "+samples.length];
  const histogram=latency.map(arr=>Array.from({length:36},(_,i)=>arr.filter(n=>n!=null&&Math.floor(n/10)===i).length));
  const affected=d.affected_count??0, total=d.endpoints??0;
  const status=e.kind==="paused"?"Paused · health gate failed":e.kind.charAt(0).toUpperCase()+e.kind.slice(1);
  const analysis=last?'<b class="'+(failed.length?'warning':'good')+'">'+(3-failed.length)+'/3</b> checks':'—';
  const success=d.availability;
  const strip='<div class="run-strip"><span>Endpoint fleet <i>/</i> '+row.strategy+' rollout</span><span>Seed '+row.seed+' <i>/</i> Logical tick '+e.seq+'</span></div>';
  const first=tile("Rollout stage",readout("Step "+stage+"/"+stages)+'<div class="decision '+(e.kind==='paused'?'warn':'pass')+'">'+status+'</div>')+
    tile("Fleet exposure",dial(share,pct(share),"var(--observed)",true)+foot(fmt(last?.endpoints??0)+" of "+fmt(row.size)+" endpoints"))+
    tile("Observation window",readout("T"+e.seq)+'<progress max="'+row.events.at(-1).seq+'" value="'+e.seq+'"></progress>'+foot("of "+row.events.at(-1).seq+" recorded ticks"))+
    tile("Analysis status",readout(analysis)+foot(last?(failed.join(" · ")||"All rollout gates passed"):"Awaiting first window"));
  const plots=plot("Response latency by endpoint · ms",latency,ranks)+tile("Request success rate",readout(pct(success))+'<progress max="1" value="'+(success??0)+'"></progress>'+foot(fmt(d.requests)+" observed requests"))+
    plot("Response latency distribution · endpoint count",samples.length?histogram:[[],[]],["0 ms","350 ms"],true);
  const bottom=plot("CPU utilization by endpoint · %",cpu,ranks)+tile("Failed requests",readout(fmt(d.errors))+foot("During selected observation"))+
    tile("Reporting coverage",dial(d.coverage,pct(d.coverage),"var(--green)")+foot(fmt(d.reporting)+" reporting"))+
    tile("Endpoint health",'<div class="pair">'+dial(total&&d.reporting?(total-affected)/total:null,total&&d.reporting?pct((total-affected)/total):"—","var(--green)")+dial(total&&d.reporting?affected/total:null,total&&d.reporting?pct(affected/total):"—","var(--observed)")+'</div>'+foot("Unaffected　 /　 Affected"));
  const note=samples.length?'Traces compare the first '+samples.length+' rollout ranks with their healthy baseline at tick '+e.seq+'.':'No endpoint traces were sampled at this tick.';
  return strip+'<div class="wall">'+first+plots+bottom+'</div><p class="trace-note">'+note+'</p><section class="replay"><div><h2>Decision replay</h2></div><div class="steps">'+row.events.map((r,i)=>'<button data-tick="'+i+'" aria-pressed="'+(index===i)+'">T'+r.seq+' '+r.kind+'</button>').join("")+'</div></section>';
}
