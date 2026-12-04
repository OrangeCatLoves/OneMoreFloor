// Inspect the real exported meshes in Chrome and capture the functioning viewer.
// Chrome must listen on localhost:9223; serve-preview.ps1 serves the output.
import {mkdir,writeFile,copyFile} from 'node:fs/promises';
import path from 'node:path';
const out=path.resolve('art-source/characters/review-02');await mkdir(out,{recursive:true});
const reviewDate=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Singapore'}).format(new Date());
const displayDate=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Singapore',day:'numeric',month:'long',year:'numeric'}).format(new Date());
const targets=await(await fetch('http://127.0.0.1:9223/json/list')).json();
const page=targets.find(t=>t.type==='page');if(!page)throw Error('No Chrome page');
const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise(r=>ws.addEventListener('open',r,{once:true}));
let id=0;const pending=new Map(),errors=[];
ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);if(m.error)p?.reject(m.error);else p?.resolve(m.result);}else if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);});
function send(method,params={}){return new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});}
async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
const pause=ms=>new Promise(r=>setTimeout(r,ms));
await send('Page.enable');await send('Runtime.enable');
await send('Network.enable');await send('Network.setCacheDisabled',{cacheDisabled:true});
await send('Emulation.setDeviceMetricsOverride',{width:1600,height:1040,deviceScaleFactor:1,mobile:false});
await send('Page.navigate',{url:'http://127.0.0.1:8766/?review='+Date.now()});
let ready=false;
for(let n=0;n<90;n++){await pause(1000);const s=await evaluate('({ready:!!window.__CAST_READY__,error:window.__CAST_ERROR__})');if(s.error)throw Error(s.error);if(s.ready){ready=true;break;}}
if(!ready)throw Error('Preview timed out');
async function shot(name){await pause(800);const r=await send('Page.captureScreenshot',{format:'jpeg',quality:90,fromSurface:true});await writeFile(path.join(out,name+'.jpg'),Buffer.from(r.data,'base64'));}
async function canvas(name){await pause(400);const rect=await evaluate("(()=>{document.querySelectorAll('#viewer > :not(canvas)').forEach(e=>e.style.visibility='hidden');const r=document.querySelector('#canvas').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,scale:1};})()");const r=await send('Page.captureScreenshot',{format:'jpeg',quality:94,clip:rect});await writeFile(path.join(out,name+'.jpg'),Buffer.from(r.data,'base64'));await evaluate("document.querySelectorAll('#viewer > :not(canvas)').forEach(e=>e.style.visibility='')");}
const checks=[];
for(const key of ['M1','M2','M3','M4','M5','F1','F2','F3','F4','F5']){
 await evaluate(`castPreview.setCharacter('${key}');`);await pause(150);
 const result=await evaluate(`(()=>{const p=castPreview,e=p.roots[p.data.designs['${key}'].female?'female':'male'];const visible=e.parts.filter(x=>x.o.visible);return {key:'${key}',categories:[...new Set(visible.map(x=>x.cat))],parts:visible.length,triangles:visible.reduce((n,x)=>n+(x.o.geometry.index?.count||x.o.geometry.attributes.position.count)/3,0),materials:visible.flatMap(x=>(Array.isArray(x.o.material)?x.o.material:[x.o.material]).map(m=>({name:m.name,vertexColors:m.vertexColors,color:m.color?.getHexString()})))};})()`);
 for(const cat of ['face','hair','body','top','bottom','shoes'])if(!result.categories.includes(cat))throw Error(key+' missing '+cat);
 checks.push(result);await shot(key+'-full');
 if(['M1','M2','F1','F2'].includes(key)){await evaluate("castPreview.setView('face')");await shot(key+'-face');await evaluate(`castPreview.comparisonView(${({M1:.65,M2:-.4,F1:.43,F2:-.43})[key]})`);await canvas(key+'-portrait');}
}
for(const gender of ['M1','F1']){await evaluate(`castPreview.setCharacter('${gender}');castPreview.setView('lineup');`);await shot(gender==='M1'?'male-lineup':'female-lineup');}
await evaluate("castPreview.setCharacter('M1');castPreview.setView('back');");await shot('M1-back');
// Exercise every modular option on both bodies; this catches missing export/name links.
const wardrobe=await evaluate(`(()=>{const p=castPreview,result=[];for(const key of ['M1','F1']){p.setCharacter(key);const e=p.roots[p.data.designs[key].female?'female':'male'],look=p.looks[key],saved=JSON.parse(JSON.stringify(look));for(const [cat,field]of [['hair','hairStyle'],['top','top'],['bottom','bottom'],['shoes','shoes'],['acc','acc']])for(const opt of [...new Set(e.parts.filter(x=>x.cat===cat).map(x=>x.opt))]){look[field]=cat==='acc'?[opt]:opt;p.refresh();const count=e.parts.filter(x=>x.o.visible&&x.cat===cat&&x.opt===opt).length;if(!count)throw Error(key+' '+cat+' '+opt+' missing');result.push({key,cat,opt,parts:count});}Object.assign(look,saved);p.refresh();}return result;})()`);
await evaluate("castPreview.setCharacter('M1');castPreview.setView('full');");
const interaction={};
await evaluate("document.getElementById('neutral').click()");
interaction.neutral=await evaluate("document.getElementById('neutral').classList.contains('active')");
await evaluate("document.getElementById('warm').click();document.getElementById('show-ref').click()");
interaction.references=[];
for(const name of ['reverse','stage','wide']){
 await evaluate(`document.querySelector('[data-image="${name}"]').click()`);await pause(300);
 const loaded=await evaluate("({open:document.getElementById('reference').open,width:document.getElementById('reference-image').naturalWidth})");
 if(!loaded.open||loaded.width!==1672)throw Error('Reference image did not load: '+name);interaction.references.push(name);
}
await evaluate("document.getElementById('close-ref').click();document.getElementById('spin').click()");await pause(200);
interaction.rotation=await evaluate('castPreview.roots.male.root.rotation.y>0');
await evaluate("castPreview.setView('full')");
await send('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});await pause(250);
await evaluate("castPreview.setView('full')");await shot('laptop-preview');
interaction.laptopLayout=await evaluate("({width:innerWidth,horizontalOverflow:document.body.scrollWidth>innerWidth,canvas:document.getElementById('canvas').clientWidth})");
if(!interaction.neutral||!interaction.rotation||interaction.laptopLayout.horizontalOverflow)throw Error('Viewer interaction/layout check failed');
const report={date:reviewDate,checks,wardrobe,interaction,errors,renderer:await evaluate('({render:castPreview.renderer.info.render,memory:castPreview.renderer.info.memory})')};
await writeFile(path.join(out,'browser-audit.json'),JSON.stringify(report,null,2));
const web=path.resolve('art-source/characters/preview');await mkdir(path.join(web,'review'),{recursive:true});
for(const key of ['M1','M2','F1','F2'])await copyFile(path.join(out,key+'-portrait.jpg'),path.join(web,'review',key+'-portrait.jpg'));
const refs={M1:[1418,302,136,155],M2:[762,308,106,134],F1:[1105,319,123,149],F2:[474,310,95,132]};
for(const [group,keys]of Object.entries({male:['M1','M2'],female:['F1','F2']})){
 const html=`<!doctype html><meta charset="utf-8"><style>*{box-sizing:border-box}body{margin:0;background:#241d21;color:#f2e5d4;font:18px Segoe UI,sans-serif;padding:35px 50px}h1{font-size:29px;margin:0 0 9px}p{color:#beaeb1;margin:0 0 24px;font-size:15px}.row{display:grid;grid-template-columns:1fr 1fr;height:490px;border-top:1px solid #755e56;gap:24px}.panel{display:flex;align-items:center;flex-direction:column;justify-content:center}.label{font-size:14px;letter-spacing:.08em;margin:12px;color:#e0c09d}.crop{height:420px;position:relative;overflow:hidden;border-radius:8px}.crop img{position:absolute;max-width:none}.model{height:420px;width:650px;object-fit:contain;border-radius:8px}.caption{font-size:13px;text-align:center;color:#c9b4aa}</style><h1>OneMoreFloor · ${group==='male'?'Male':'Female'} reference studies</h1><p>Original image crops beside the actual exported meshes. Camera, pose and lighting differ; this is a likeness review, not a claim of an exact match.</p>`+keys.map(key=>{const[x,y,w,h]=refs[key];return `<div class="row"><div class="panel"><div class="label">${key} · ORIGINAL REFERENCE</div><div class="crop" style="aspect-ratio:${w}/${h}"><img src="references/reverse.png" style="width:${1672/w*100}%;left:${-x/w*100}%;top:${-y/h*100}%"></div></div><div class="panel"><div class="label">${key} · EXPORTED 3D STUDY</div><img class="model" src="review/${key}-portrait.jpg"></div></div>`;}).join('')+`<p class="caption">${displayDate} · Four observed characters, six additional variations · Geometry remains a work in progress.</p>`;
 await writeFile(path.join(web,'comparison-'+group+'.html'),html);
 await send('Emulation.setDeviceMetricsOverride',{width:1600,height:1200,deviceScaleFactor:1,mobile:false});
 await send('Page.navigate',{url:'http://127.0.0.1:8766/comparison-'+group+'.html'});await pause(700);await shot(group+'-reference-comparison');
}
console.log(JSON.stringify({characters:checks.length,options:wardrobe.length,errors:errors.length,captures:out}));ws.close();
if(errors.length)process.exitCode=1;
