import {monitor} from "./monitor.js";

const policies = {canary:[1,100], progressive:[1,5,25,50,100], immediate:[100]};
let session;

function createRun(options) {
  const {size, seed, strategy, fault, agent} = options;
  let random = seed;
  const fleet = Array.from({length:size}, () => {
    random = (Math.imul(random,1664525)+1013904223) >>> 0;
    return {legacy:random/4294967296 < .01, revision:1};
  });
  const incompatible = fleet.filter(endpoint=>endpoint.legacy && agent===3).length;
  if(incompatible) throw Error(incompatible+" legacy endpoints require agent v2 support. Select version 2 to continue.");
  const row = {size,seed,strategy,fault,events:[{seq:0,kind:"accepted",detail:{}}]};
  return {row,fleet,traces:{},stage:0,passes:0,done:false,affected:0,options};
}

function advance(run) {
  const {row,fleet,traces} = run;
  const seq = row.events.length;
  const previous = row.events.at(-1).kind;
  const append = (kind,detail)=>row.events.push({seq,kind,detail});
  if(previous==="paused"){
    for(const endpoint of fleet) endpoint.revision=1;
    append("restored",{restored:run.exposed});
    return;
  }
  const verifying = previous==="restored";
  const percent = policies[row.strategy][run.stage];
  const count = Math.ceil(row.size*percent/100);
  run.exposed=count;
  const samples=[], latencies=[];
  let affected=0, errors=0;
  for(let i=0;i<count;i++){
    const endpoint=fleet[i];
    if(!verifying) endpoint.revision=2;
    const candidate=endpoint.revision===2;
    const jitter=((i*2654435761+row.seed+seq*97)%997)%17;
    const baseline=[45+jitter,20+jitter];
    const silent=candidate && row.fault==="silent";
    const failed=candidate && (row.fault==="broad" || (row.fault==="rare" && endpoint.legacy));
    const observed=silent?[null,null]:failed?[330+jitter,75+jitter]:baseline;
    if(i<40)samples.push([baseline,observed]);
    if(!silent)latencies.push(observed[0]);
    if(failed){affected++;errors+=30;}
  }
  run.affected=Math.max(run.affected,affected);
  traces[[row.seed,verifying?"none":row.fault,seq,samples.length].join("/")]=samples;
  latencies.sort((a,b)=>a-b);
  const reporting=latencies.length, requests=reporting*100;
  const p95=latencies[Math.ceil(reporting*.95)-1]??null;
  const failed_checks=[];
  if(reporting/count<.95)failed_checks.push("telemetry coverage");
  if(errors>requests*.02)failed_checks.push("error rate");
  if(p95>200)failed_checks.push("p95 latency");
  const detail={endpoints:count,reporting,requests,errors,coverage:reporting/count,
    availability:requests?1-errors/requests:null,latency_p95:p95,affected_count:affected,failed_checks};
  if(verifying){
    const verified=fleet.every(e=>e.revision===1)&&!failed_checks.length;
    append(verified?"recovered":"recovery_failed",detail);
    run.done=true;
    return;
  }
  detail.stage_pct=percent;
  if(failed_checks.length)append("paused",detail);
  else if(++run.passes<2)append("window",detail);
  else if(percent===100){append("healthy",detail);run.done=true;}
  else {append("promoted",detail);run.stage++;run.passes=0;}
}

export function showDemo(root){
  root.innerHTML=`
    <form class="controls">
      <label>Fleet size<input name="size" type="number" min="1" max="10000" required value="10000"></label>
      <label>Seed<input name="seed" type="number" min="0" max="2147483647" required value="42"></label>
      <label>Minimum agent<select name="agent"><option>2</option><option>3</option></select></label>
      <label>Policy<select name="strategy"><option value="canary">Canary</option><option value="progressive">Progressive</option><option value="immediate">Immediate</option></select></label>
      <label>Scenario<select name="fault"><option value="broad">Widespread errors</option><option value="none">Healthy release</option><option value="rare">Legacy Windows fault</option><option value="silent">Missing telemetry</option></select></label>
      <button class="primary">Start rollout</button>
    </form>
    <p class="demo-note">This simulation runs in your tab. Try the same seed with immediate and canary deployment to compare exposure.</p>
    <div role="status" class="result"></div><div class="dashboard"></div>`;
  const form=root.querySelector("form");
  const result=root.querySelector(".result");
  const dashboard=root.querySelector(".dashboard");
  function draw(index=session.row.events.length-1){
    const {row,traces,done,affected,exposed}=session;
    const latest=row.events.at(-1);
    form.querySelectorAll("input,select,button").forEach(el=>el.disabled=!done);
    result.textContent=done?
      "Final outcome · "+latest.kind+" · "+exposed.toLocaleString()+" exposed · "+affected.toLocaleString()+" affected"+
      (latest.kind==="recovered"?" · Prior revisions and fresh health verified.":affected?" · Aggregate gates passed despite endpoint failures.":""):
      "Running · "+latest.kind+" · Tick "+latest.seq;
    dashboard.innerHTML=monitor(row,index,traces);
    dashboard.querySelectorAll("[data-tick]").forEach(button=>{
      button.disabled=!done;
      button.onclick=()=>draw(Number(button.dataset.tick));
    });
  }
  form.onsubmit=event=>{
    event.preventDefault();
    const options=Object.fromEntries(new FormData(form));
    for(const key of ["size","seed","agent"])options[key]=Number(options[key]);
    try{session=createRun(options);}
    catch(error){result.textContent="Validation blocked rollout · "+error.message;dashboard.replaceChildren();session=null;return;}
    const current=session;
    draw();
    const timer=setInterval(()=>{
      advance(current);
      if(current.done)clearInterval(timer);
      current.render();
    },700);
    current.render=draw;
  };
  if(session){
    session.render=draw;
    for(const [key,value] of Object.entries(session.options))form.elements.namedItem(key).value=value;
    draw();
  }
}
