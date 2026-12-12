import { monitor } from "./monitor.js";
let replayTick = null, traces = {};
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "—").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const human = value => typeof value === "number" ? value.toLocaleString(undefined,{maximumFractionDigits:2}) : value ?? "—";
const cards = items => '<div class="grid">'+items.map(([k,v])=>'<div class="card"><span class="label">'+esc(k)+'</span><strong>'+esc(human(v))+'</strong></div>').join("")+'</div>';
const table = (headers,rows) => !rows.length ? '<p class="empty">No records yet. Start a deployment to populate this view.</p>' : '<table><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(human(v))+'</td>').join("")+'</tr>').join("")+'</tbody></table>';
const panel = (title,html) => '<section class="panel"><h2>'+esc(title)+'</h2>'+html+'</section>';
const select = (id,title,values,current) => '<label>'+esc(title)+'<select id="'+id+'">'+values.map(([v,label])=>'<option value="'+esc(v)+'" '+(v===current?"selected":"")+'>'+esc(label)+'</option>').join("")+'</select></label>';
let runs=[], live=false, tab="Overview", fault="broad", strategy="canary", stream, activeRun, fleets=[], deployed=[];
const views=["Overview","Run demo","Benchmarks","Deployments","Create deployment","Validator","Endpoint fleet","Live health","Incident reports","Rollback history","Settings"];
const scenarios=[["broad","Widespread errors"],["rare","Legacy Windows fault"],["silent","Missing telemetry"],["none","Healthy release"]];
const strategies=["canary","progressive","immediate"].map(s=>[s,s]);
const defaults={size:10000,seed:42};
let prefs={...defaults};
try { Object.assign(prefs,JSON.parse(localStorage.getItem("releaseguard.settings")||"{}")); } catch {}
async function api(path,body,headers={}) {
  const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json",...headers},body:JSON.stringify(body)});
  const data=await r.json(); if(!r.ok) throw Error(typeof data.detail==="string"?data.detail:JSON.stringify(data.detail)); return data;
}
function bind(id,event,fn){const el=$(id);if(el) el.addEventListener(event,async()=>{try{$("status").textContent="";await fn()}catch(e){$("status").textContent=e.message}})}
function timeline(events){return table(["Tick","Decision","Exposed","Coverage","Errors","p95 latency","Gate failures"],events.map(e=>[e.seq,e.kind,e.detail.endpoints,e.detail.coverage==null?null:Math.round(e.detail.coverage*100)+"%",e.detail.errors,e.detail.latency_p95==null?null:e.detail.latency_p95+" ms",e.detail.failed_checks?.join(", ")]))}
function comparison(rows){return rows.map(r=>'<p><b>'+esc(r.strategy)+'</b> · '+esc(human(r.exposed))+' exposed / '+esc(human(r.affected))+' affected</p><div class="bar"><i style="width:'+100*r.exposed/r.size+'%"></i></div>').join("")}
function render(){
  $("tabs").innerHTML=views.filter(t=>live||["Overview","Run demo","Benchmarks","Incident reports","Rollback history"].includes(t)).map(t=>'<button '+(tab===t?'class="active" aria-current="page"':'')+'>'+t+'</button>').join("");
  $("tabs").querySelectorAll("button").forEach(b=>b.onclick=()=>{stream?.close();tab=b.textContent;history.replaceState(null,"",location.pathname+(tab==="Run demo"?"#demo":""));render()});
  $("heading").textContent=tab==="Overview"?"Rollout monitoring dashboard":tab;
  $("mode").textContent=tab==="Run demo"?"Browser simulation":live?"Local operator console":"Recorded experiment replay";
  $("status").textContent="";
  if(tab==="Run demo"){
    $("view").innerHTML='<div id="sandbox"></div>';
    showDemo($("sandbox"));
    return;
  }
  const row=runs.find(r=>r.fault===fault&&r.strategy===strategy);
  const peers=runs.filter(r=>r.fault===fault);
  const controls='<div class="controls">'+select("fault","Recorded scenario",scenarios,fault)+select("strategy","Policy",strategies,strategy)+'</div>';
  const liveSelect=select("run","Deployment",deployed.map(r=>[String(r.id),"#"+r.id+" · "+r.state]),String(activeRun?.id));
  const fleetSelect=select("fleet","Fleet",fleets.map(f=>[String(f.id),"#"+f.id+" · "+f.size+" endpoints"]),String(fleets[0]?.id));
  const config='<label>Configuration · JSON or YAML<textarea id="config">schema: 1\nname: candidate\ncache_mb: 64\nmin_agent: 2</textarea></label>';
  let html="";
  if(tab==="Overview"||tab==="Benchmarks"){
    html=controls+(tab==="Overview"?monitor(row,replayTick??row.detect_tick??row.events.length-1,traces):cards([["Fleet",row.size],["Exposed",row.exposed],["Affected",row.affected],["Recovery ticks",row.recovery_ticks]]))+
      '<div class="columns">'+panel("Exposure by policy",comparison(peers))+panel("Run summary",table(["Measurement","Result"],[["Fleet seed",row.seed],["Endpoints affected",row.affected],["Release outcome",row.state],["Wall time",human(row.seconds*1000)+" ms"]]))+'</div>'+
      (tab==="Overview"?panel("Recorded decision timeline",timeline(row.events)):panel("Measured runtime",table(["Policy","CPU ms","Wall ms","Recovery ms","Database bytes"],peers.map(r=>[r.strategy,r.cpu_seconds*1000,r.seconds*1000,r.recovery_seconds===null?null:r.recovery_seconds*1000,r.database_bytes]))));
  }else if(tab==="Settings"){
    html=panel("New fleet defaults",'<div class="controls"><label>Endpoint count<input id="size" type="number" min="1" max="10000" value="'+Number(prefs.size)+'"></label><label>Seed<input id="seed" type="number" value="'+Number(prefs.seed)+'"></label><button id="save">Save locally</button></div>');
  }else if(tab==="Create deployment"||tab==="Validator"){
    html=panel(tab,'<div class="controls">'+fleetSelect+'<button id="newfleet">Initialize fleet</button></div>'+config+'<div class="controls">'+(tab==="Create deployment"?select("plan","Strategy",strategies,"canary")+select("injection","Synthetic fault",scenarios,"none"):"")+'<button class="primary" id="submit">'+(tab==="Validator"?"Validate":"Start rollout")+'</button></div><pre id="result"></pre>');
  }else if(tab==="Endpoint fleet"){
    html=panel("Endpoint inventory",'<div class="controls">'+fleetSelect+'<button id="lookup">Inspect fleet</button></div><div id="inventory"></div>');
  }else if(tab==="Deployments"){
    html=panel("Deployment history",table(["Run","Fleet","State","Tick","Exposed"],deployed.map(r=>[r.id,r.fleet,r.state,r.tick,r.exposed]))+'<button id="refresh">Refresh</button>');
  }else if(live){
    html=panel(tab,'<div class="controls">'+liveSelect+'<button id="watch">Inspect deployment</button>'+(tab==="Live health"?'<button id="rollback">Request rollback</button>':'')+'</div><div id="details"></div>');
  }else{
    if(tab==="Incident reports"){
      const pause=row.events.find(e=>e.kind==="paused");
      html=controls+(pause?panel("Failed health checks",table(["Tick","Policy","Failed checks","Affected endpoints"],[[pause.seq,row.strategy,pause.detail.failed_checks.join(", "),row.affected]]))+panel("Incident evidence",timeline(row.events)):panel("Incident evidence",'<p class="empty">No rollback incident was recorded for this run.</p>'));
    }else{
      const recoveries=runs.filter(r=>r.state==="recovered");
      html=panel("Verified recoveries",table(["Scenario","Policy","Endpoints restored","Recovery ticks","Recovery time"],recoveries.map(r=>[scenarios.find(s=>s[0]===r.fault)[1],r.strategy,r.exposed,r.recovery_ticks,human(r.recovery_seconds*1000)+" ms"])));
    }
  }
  $("view").innerHTML=html;
  bind("fault","change",()=>{fault=$("fault").value;replayTick=null;render();$("fault").focus()});bind("strategy","change",()=>{strategy=$("strategy").value;replayTick=null;render();$("strategy").focus()});
  document.querySelectorAll("[data-tick]").forEach(b=>b.onclick=()=>{replayTick=Number(b.dataset.tick);render();document.querySelectorAll("[data-tick]")[replayTick].focus()});
  bind("newfleet","click",async()=>{await api("v1/fleets",prefs);await refresh();render()});
  bind("refresh","click",async()=>{await refresh();render()});
  bind("lookup","click",async()=>{const rows=await api("v1/fleets/"+Number($("fleet").value));$("inventory").innerHTML=table(["Profile","Revision","Count"],rows.map(r=>[r.profile,r.revision,r.endpoints]))});
  bind("save","click",()=>{const size=Number($("size").value),seed=Number($("seed").value);if(!Number.isInteger(size)||size<1||size>10000||!Number.isInteger(seed)||seed<0||seed>2147483647)throw Error("Enter a valid fleet size and seed.");prefs={size,seed};localStorage.setItem("releaseguard.settings",JSON.stringify(prefs));$("status").textContent="Defaults saved."});
  bind("submit","click",async()=>{
    const fleet=Number($("fleet").value); if(!fleet)throw Error("Initialize a fleet first.");
    const report=await api("v1/validations",{fleet,source:$("config").value});$("result").textContent=JSON.stringify(report,null,2);
    if(!report.valid||tab==="Validator")return;
    const r=await api("v1/deployments",{fleet,config:report.config,strategy:$("plan").value,fault:$("injection").value},{"Idempotency-Key":crypto.randomUUID()});
    await refresh();activeRun={id:r.id};tab="Live health";render();await watch(r.id);
  });
  bind("watch","click",()=>watch(Number($("run").value)));
  bind("rollback","click",async()=>{const id=Number($("run").value);await api("v1/deployments/"+id+"/rollback",{});await watch(id)});
}
async function watch(id){
  stream?.close(); if(!id)throw Error("Create a deployment first.");
  const update=async()=>{const r=await api("v1/deployments/"+id);activeRun=r;if(!$("details"))return;
    $("details").innerHTML=cards([["State",r.state],["Exposed",r.exposed],["Affected",r.affected]])+timeline(r.events)+(r.follow_up?'<p>'+esc(r.follow_up)+'</p>':"")+ '<pre>'+esc(JSON.stringify(r.changes,null,2))+'</pre>';
    if(["healthy","recovered","recovery_failed"].includes(r.state)){stream?.close();await refresh()}};
  await update(); if(["healthy","recovered","recovery_failed"].includes(activeRun.state))return;
  stream=new EventSource("v1/deployments/"+id+"/events");stream.onmessage=()=>update().catch(e=>$("status").textContent=e.message);
}
async function refresh(){[fleets,deployed]=await Promise.all([api("v1/fleets"),api("v1/deployments")])}
import {showDemo} from "./demo.js";
try{
  if(location.hash==="#demo")tab="Run demo";
  const [data, detail]=await Promise.all([api("replay.json"),api("traces.json")]);runs=data.runs;traces=detail;
  if(!location.hostname.endsWith("github.io")){try{await refresh();live=true}catch{}}
  $("status").textContent="";$("mode").textContent=live?"Local operator console":"Recorded experiment replay";render();
}catch(e){$("status").textContent="Experiment data unavailable: "+e.message;const retry=document.createElement("button");retry.textContent="Retry";retry.onclick=()=>location.reload();$("status").append(" ",retry)}
