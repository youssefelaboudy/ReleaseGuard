const number = n => n.toLocaleString(undefined,{maximumFractionDigits:2});
const cell = (label,value,note) => '<article class="metric"><h2>'+label+'</h2><strong>'+value+'</strong><small>'+note+'</small></article>';

function graph(title, events, key, scale, unit, ceiling) {
  const points=events.filter(e=>Object.hasOwn(e.detail,key)).map(e=>({
    tick:e.seq, value:e.detail[key]===null?null:e.detail[key]*scale
  }));
  const valid=points.filter(p=>p.value!==null);
  if(!valid.length) return '<article class="plot"><h2>'+title+'</h2><p class="empty">No reported observations in this window.</p></article>';
  const max=ceiling || Math.max(1,...valid.map(p=>p.value));
  const last=events[events.length-1].seq;
  const x=t=>44+272*t/Math.max(1,last);
  const y=v=>90-75*v/max;
  const marks=[0,.5,1].map(f=>'<path class="rule" d="M44 '+y(max*f)+'H316"/><text x="36" y="'+(y(max*f)+4)+'" text-anchor="end">'+number(max*f)+'</text>').join("");
  const dots=valid.map(p=>'<circle cx="'+x(p.tick)+'" cy="'+y(p.value)+'" r="3.5"><title>Tick '+p.tick+' · '+number(p.value)+unit+'</title></circle>').join("");
  // Missing observations stay visibly disconnected, including restore-only ticks.
  const lines=valid.slice(1).map((p,i)=>p.tick===valid[i].tick+1?'<path class="trace" d="M'+x(valid[i].tick)+' '+y(valid[i].value)+' L'+x(p.tick)+' '+y(p.value)+'"/>':"").join("");
  const current=points.at(-1);
  return '<article class="plot"><h2>'+title+'</h2><div class="reading">'+(current.value===null?'—':number(current.value))+' <small>'+unit+'</small></div><svg viewBox="0 0 336 114" role="img" aria-label="'+title+' by logical tick">'+marks+lines+dots+'<text x="44" y="109">T0</text><text x="316" y="109" text-anchor="end">T'+last+'</text></svg></article>';
}

export function monitor(row,position){
  const events=row.events.slice(0,position+1);
  const event=events.at(-1);
  const windows=events.filter(e=>e.detail.stage_pct!==undefined);
  const exposed=Math.max(0,...windows.map(e=>e.detail.endpoints));
  const percent=100*exposed/row.size;
  const failed=windows.flatMap(e=>e.detail.failed_checks||[]);
  const state=event.kind.replaceAll("_"," ");
  const gauge='<article class="metric gauge"><h2>Fleet exposure</h2><div><svg viewBox="0 0 110 60" aria-hidden="true"><path d="M5 54a50 50 0 0 1 100 0" pathLength="100"/><path class="fill" d="M5 54a50 50 0 0 1 100 0" pathLength="100" stroke-dasharray="'+percent+' 100"/></svg><strong>'+number(percent)+'<small>%</small></strong></div><small>'+number(exposed)+' of '+number(row.size)+' endpoints</small></article>';
  return '<div class="metrics">'+cell("Rollout decision",state,"Event at logical tick "+event.seq)+gauge+
    cell("Failed checks",String(failed.length),failed.length?[...new Set(failed)].join(" · "):"Across observed rollout windows")+
    cell("Verified recovery",event.kind==="recovered"?number(row.recovery_ticks)+' <em>ticks</em>':"—",event.kind==="recovered"?"From pause to verification":"Awaiting recovery evidence")+'</div>'+
    '<section class="replay"><div><h2>Decision replay</h2><span class="mono">T'+event.seq+' / T'+row.events.at(-1).seq+'</span></div><div class="steps" role="group" aria-label="Replay tick">'+row.events.map((e,i)=>'<button data-tick="'+i+'" aria-pressed="'+(position===i)+'"><small>T'+e.seq+'</small>'+e.kind+'</button>').join("")+'</div></section>'+
    '<div class="charts">'+graph("Request error rate",events,"error_rate",100,"%",100)+graph("Response latency · p95",events,"latency_p95",1,"ms",null)+graph("Telemetry coverage",events,"coverage",100,"%",100)+'</div>';
}
