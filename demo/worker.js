let model;
fetch('../assets/model.json').then(r=>{if(!r.ok)throw new Error('model load failed');return r.json()}).then(m=>{
 model=m;postMessage({type:'ready'});
}).catch(e=>postMessage({type:'error',error:e.message}));
onmessage=e=>{
 try{
  const p=e.data.pixels;if(!model||!Array.isArray(p)||p.length!==64||p.some(x=>!Number.isFinite(x)||x<0||x>1))throw Error('invalid input');
  const t=performance.now();
  const scores=model.weights.map((row,i)=>row.reduce((s,w,j)=>s+w*p[j],model.bias[i]));
  const idx=scores.indexOf(Math.max(...scores));
  postMessage({type:'prediction',label:model.classes[idx],compute_ms:performance.now()-t});
 }catch(e){postMessage({type:'error',error:e.message})}
};
