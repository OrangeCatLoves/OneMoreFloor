// Exercise the actual exported GLB and capture its comparison, not a proxy image.
import {mkdir,writeFile} from 'node:fs/promises';
const output='art-source/characters/review-03';await mkdir(output,{recursive:true});
const tabs=await(await fetch('http://127.0.0.1:9223/json/list')).json();
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
await new Promise(r=>ws.addEventListener('open',r,{once:true}));
let id=0;const pending=new Map(),errors=[];
ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result);}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);});
const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function shot(name){await wait(1000);const r=await send('Page.captureScreenshot',{format:'jpeg',quality:94});await writeFile(`${output}/${name}.jpg`,Buffer.from(r.data,'base64'));}
await send('Runtime.enable');await send('Network.enable');await send('Network.setCacheDisabled',{cacheDisabled:true});
await send('Emulation.setDeviceMetricsOverride',{width:1600,height:1100,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:'http://127.0.0.1:8766/hero-review.html?audit='+Date.now()});
let ready=false;for(let i=0;i<90;i++){await wait(500);ready=await evaluate('Boolean(window.__HERO_READY__)');if(ready)break;}
if(!ready)throw Error('Hero preview did not load');
const counts=await evaluate(`(()=>{let meshes=0,triangles=0,invalidPositions=0;heroPreview.root.traverse(o=>{if(!o.isMesh)return;meshes++;const p=o.geometry.attributes.position;for(let i=0;i<p.array.length;i++)if(!Number.isFinite(p.array[i]))invalidPositions++;triangles+=(o.geometry.index?o.geometry.index.count:p.count)/3;});return{meshes,triangles,invalidPositions};})()`);
await shot('F1-reference-comparison');
await evaluate('heroPreview.compare(true)');await shot('F1-before-comparison');
await evaluate('heroPreview.compare(false)');
for(const view of ['full','face','back']){await evaluate(`heroPreview.view('${view}')`);await shot('F1-'+view);}
await evaluate("document.getElementById('light').click()");await shot('F1-neutral-back');
await evaluate("document.getElementById('light').click();document.getElementById('rotate').click()");await wait(600);const rotation=await evaluate('heroPreview.root.rotation.y');await evaluate("document.getElementById('rotate').click();heroPreview.view('portrait')");
await send('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});await shot('laptop-preview');
const audit={date:'2026-12-05',ready,counts,rotationWorks:rotation>0,views:['full','portrait','face','back'],comparisonTabs:2,lightingModes:2,errors,scope:'F1 only; other nine characters remain rejected draft 2'};
await writeFile(`${output}/browser-audit.json`,JSON.stringify(audit,null,2)+'\n');console.log(JSON.stringify(audit,null,2));ws.close();
