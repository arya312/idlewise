'use strict';
const $=s=>document.getElementById(s);
const now=()=>performance.now();
let samples=[],idx=0,worker=null,readyResolve,readyReject,answerResolve,answerReject,workerStarted=0,active=0,starts=0,stops=0,sessionStart=now(),events=[],latencies=[],errors=0,ema=null,lastArrival=null,idleTimer=null,intervals=[],busy=false,policy='adaptive',setupError=false;
const pctl=(a,q)=>{let x=[...a].sort((a,b)=>a-b);if(!x.length)return null;let i=(x.length-1)*q,k=Math.floor(i);return x[k]+(x[Math.ceil(i)]-x[k])*(i-k)};
function event(action,detail){events.unshift({t:(now()-sessionStart)/1000,action,detail});events=events.slice(0,60);render()}
function endWorker(reason){
 clearTimeout(idleTimer);idleTimer=null;
 if(worker){worker.terminate();worker=null;active+=now()-workerStarted;intervals.push([workerStarted,now()]);stops++;event('Release',reason)}
}
function waitFor(type,send){
 return new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{if(type==='ready'){readyResolve=readyReject=null}else{answerResolve=answerReject=null}reject(Error('worker timed out'))},5000);
  const ok=x=>{clearTimeout(timer);resolve(x)},bad=x=>{clearTimeout(timer);reject(x)};
  if(type==='ready'){readyResolve=ok;readyReject=bad}else{answerResolve=ok;answerReject=bad}
  send();
 })
}
async function boot(){
 if(worker)return 0;
 workerStarted=now();starts++;
 worker=new Worker('worker.js');
 worker.onmessage=e=>{
  const d=e.data;
  if(d.type==='ready'){const r=readyResolve;readyResolve=readyReject=null;r?.(d)}
  if(d.type==='prediction'){const r=answerResolve;answerResolve=answerReject=null;r?.(d)}
  if(d.type==='error'){const r=readyReject||answerReject;readyResolve=readyReject=answerResolve=answerReject=null;r?.(Error(d.error))}
 };
 worker.onerror=()=>{const r=readyReject||answerReject;readyResolve=readyReject=answerResolve=answerReject=null;r?.(Error('worker error'))};
 await waitFor('ready',()=>{});
 const ms=now()-workerStarted;event('Start',ms.toFixed(1)+' ms readiness');return ms
}
function ttl(){
 const base=Number($('ttl').value);
 if(policy==='always')return null;
 if(policy==='per_request')return 0;
 if(policy==='fixed')return base;
 return Math.max(.12,Math.min(1.5,3*(ema??base)));
}
async function infer(sample){
 const arrival=now();clearTimeout(idleTimer);idleTimer=null;
 if(lastArrival!==null){const gap=(arrival-lastArrival)/1000;ema=ema===null?gap:.75*ema+.25*gap}
 lastArrival=arrival;const cold=!worker;
 try{
  const start=cold?await boot():0;
  const response=await waitFor('prediction',()=>worker.postMessage({pixels:sample.pixels}));
  const latency=now()-arrival;latencies.push(latency);
  $('predicted').textContent=response.label;
  const keep=ttl();
  event('Predict',`${cold?'Cold':'Warm'} · ${latency.toFixed(1)} ms · digit ${response.label}`);
  if(keep===0)endWorker('Per-request policy');
  else if(keep!==null)idleTimer=setTimeout(()=>endWorker('Idle timeout'),keep*1000);
  return {latency,start,correct:response.label===sample.expected};
 }catch(e){errors++;event('Error','Worker unavailable');endWorker('Error');throw e}
}
function render(){
 const millis=active+(worker?now()-workerStarted:0);
 $('requests').textContent=latencies.length;$('errors').textContent=errors+' failed';
 const p=pctl(latencies,.95);$('latency').textContent=p===null?'—':p.toFixed(1)+' ms';
 $('active').textContent=(millis/1000).toFixed(2)+' s';
 const rate=Number($('rate').value);$('cost').textContent='$'+(millis/3600000*Math.max(0,Number.isFinite(rate)?rate:0)).toFixed(6);
 $('count').textContent=`${starts} starts · ${stops} stops`;
 $('workerStatus').classList.toggle('live',!!worker);$('workerStatus').innerHTML='<span></span>'+(worker?'Active':'Released');
 const tbody=$('events');tbody.textContent='';
 if(!events.length){const tr=tbody.insertRow();const td=tr.insertCell();td.colSpan=3;td.textContent='Run an inference to see live events.'}
 for(const e of events.slice(0,12)){let tr=tbody.insertRow();for(const val of [e.t.toFixed(2)+' s',e.action,e.detail])tr.insertCell().textContent=val}
 const t=now(),lo=Math.max(sessionStart,t-6000),len=Math.max(1,t-lo),span=[...intervals,...(worker?[[workerStarted,t]]:[])];
 $('trace').textContent='';
 for(let i=0;i<60;i++){let at=lo+(i+.5)/60*len,c=document.createElement('i');if(span.some(([a,b])=>a<=at&&at<=b))c.className='on';$('trace').appendChild(c)}
}
function showSample(i){
 idx=i%samples.length;const s=samples[idx];$('expected').textContent=s.expected;$('predicted').textContent='—';$('pixels').textContent='';
 s.pixels.forEach(x=>{let el=document.createElement('i'),v=Math.round(255*x);el.style.backgroundColor=`rgb(${v},${v},${v})`;$('pixels').append(el)})
}
function setBusy(v){busy=v;for(const id of ['infer','burst','policy','next','reset','ttl'])$(id).disabled=v||setupError}
async function reset(){
 endWorker('Reset');events=[];latencies=[];errors=0;active=0;starts=stops=0;ema=lastArrival=null;intervals=[];sessionStart=now();$('predicted').textContent='—';render();
 if(policy==='always'){try{setBusy(true);await boot()}catch(e){endWorker('Error');$('statusText').textContent=e.message}finally{setBusy(false)}}
}
$('ttl').oninput=()=>{$('ttlValue').textContent=Number($('ttl').value).toFixed(2)+' s'};
$('policy').onchange=async()=>{policy=$('policy').value;$('policyHelp').textContent={adaptive:'Adaptive: recent interarrival gaps × 3, bounded at 0.12–1.5 seconds.',fixed:'Release the worker after the selected idle timeout.',always:'Keep the worker active until reset or policy change.',per_request:'Release the worker right after each prediction.'}[policy];await reset();$('statusText').textContent='Policy changed. Ready for requests.'};
$('next').onclick=()=>showSample(idx+1);$('reset').onclick=async()=>{await reset();$('statusText').textContent='Session reset.'};
$('infer').onclick=async()=>{if(busy)return;setBusy(true);try{const r=await infer(samples[idx]);$('statusText').textContent=r.correct?'Correct prediction.':'Prediction differs from held-out label.'}catch(e){$('statusText').textContent=e.message}finally{setBusy(false)}};
$('burst').onclick=async()=>{if(busy)return;setBusy(true);let good=0,fail=0;const t=now();
 for(let i=0;i<24;i++){
  const scheduled=[150,2100,4100][Math.floor(i/8)]+(i%8)*70;
  await new Promise(r=>setTimeout(r,Math.max(0,t+scheduled-now())));
  showSample(idx+1);$('statusText').textContent=`Workload: request ${i+1} of 24`;
  try{if((await infer(samples[idx])).correct)good++}catch(e){fail++}
 }await new Promise(r=>setTimeout(r,Math.max(0,t+6000-now())));
 $('statusText').textContent=`Finished: ${24-fail} successful, ${good} correct, ${fail} failed. Actual browser CPU results.`;setBusy(false)
};
(async()=>{
 setBusy(true);try{
  const r=await fetch('../assets/heldout.json');if(!r.ok)throw Error('Unable to load samples');samples=await r.json();showSample(0);$('statusText').textContent='Ready. Try one request, then run the workload.';
 }catch(e){setupError=true;$('statusText').textContent=e.message}finally{setBusy(false)}
 try{const r=await fetch('../results/benchmark.json');if(!r.ok)throw Error('Unavailable');const b=await r.json();
 let h='<div class="tablewrap"><table><thead><tr><th>Policy</th><th>Requests</th><th>Starts</th><th>Uptime</th><th>p95 latency</th><th>100 ms SLO misses</th></tr></thead><tbody>';
 for(const k of ['always','fixed','adaptive','per_request']){const m=b.policies[k].summary;h+=`<tr><td>${k.replace('_',' ')}</td><td>${m.successes}/${m.requests}</td><td>${m.starts}</td><td>${m.active_s.toFixed(3)} s</td><td>${m.p95_ms.toFixed(2)} ms</td><td>${m.slo_misses}</td></tr>`}
 $('benchContent').innerHTML=h+'</tbody></table></div>';
 }catch(e){$('benchContent').textContent='Recorded benchmark unavailable. See the repository results.'}
 render();setInterval(render,250);
})();
