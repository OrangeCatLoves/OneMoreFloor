// Read-only browser inspection by default; optional expression/capture for review.
import {writeFile} from 'node:fs/promises';
const tabs=await(await fetch('http://127.0.0.1:9223/json/list')).json();
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
await new Promise(r=>ws.addEventListener('open',r,{once:true}));
let id=0;const pending=new Map();
ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result);}});
function send(method,params={}){return new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});}
const expression=process.argv[2]||'({ready:window.__CAST_READY__,error:window.__CAST_ERROR__})';
const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
console.log(JSON.stringify(r.exceptionDetails||r.result.value,null,2));
if(process.argv[3]){await new Promise(r=>setTimeout(r,1200));const image=await send('Page.captureScreenshot',{format:'jpeg',quality:92});await writeFile(process.argv[3],Buffer.from(image.data,'base64'));}
ws.close();
