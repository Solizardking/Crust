// SPDX-License-Identifier: Apache-2.0
// A fixture-only client for the pinned Kitesurf CDP interface. No general CDP proxy.
import { createHash } from 'node:crypto';
export const UPSTREAM = '8ff319c88fac563716dd1acfcff75d340fb8e750';
export const ENDPOINT = 'ws://127.0.0.1:8787/devtools/browser';
export const FIXTURE = 'http://127.0.0.1:8788/fixture';
export const BODY = '<!doctype html><title>Crust Surf fixture</title><main><h1>Crust Surf</h1><p>Evidence before action.</p></main>';
const sha = value => createHash('sha256').update(value).digest('hex');
const allowed = new Set(['Browser.getVersion','Kitesurf.setOutboundFilters','Target.createTarget','Target.attachToTarget','Target.closeTarget','Page.enable','Page.navigate','Runtime.evaluate']);
const fixedEval = '({title:document.title,text:document.querySelector("main").textContent})';
const pause = ms => new Promise(resolve=>setTimeout(resolve,ms));
export function validateEndpoint(value) {
  if (value !== ENDPOINT) throw new Error('Only the explicit loopback Kitesurf endpoint is permitted');
  return value;
}
export class Wire {
  #ws; #id=0; #pending=new Map(); #closed=false;
  constructor(ws) {
    this.#ws=ws;
    ws.addEventListener('message', event=> {
      try {
        if(typeof event.data !== 'string' || event.data.length>1_000_000) throw Error('Invalid or oversized CDP message');
        const msg=JSON.parse(event.data);
        if(!Number.isSafeInteger(msg.id)) return; // unrelated events
        const p=this.#pending.get(msg.id); if(!p) return;
        this.#pending.delete(msg.id);clearTimeout(p.timer);
        if(msg.error) p.reject(Error('CDP command rejected')); else if(!msg.result||typeof msg.result!=='object') p.reject(Error('Invalid CDP response')); else p.resolve(msg.result);
      } catch(e) { this.close(e); }
    });
    ws.addEventListener('close',()=>this.close(Error('CDP disconnected')));
    ws.addEventListener('error',()=>this.close(Error('CDP transport failed')));
  }
  request(method,params={},sessionId) {
    if(this.#closed||!allowed.has(method)) throw Error('CDP method refused');
    if(method==='Target.createTarget' && params.url!=='about:blank') throw Error('Target URL refused');
    if(method==='Kitesurf.setOutboundFilters' && JSON.stringify(params)!==JSON.stringify({allowRequestPattern:['^http://127[.]0[.]0[.]1:8788/fixture$'],allowResourceTypes:['Document']})) throw Error('Egress policy refused');
    if(method==='Page.navigate' && params.url!==FIXTURE) throw Error('Navigation refused');
    if(method==='Runtime.evaluate' && params.expression!==fixedEval) throw Error('Arbitrary JS refused');
    const id=++this.#id;
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{this.#pending.delete(id);reject(Error('CDP timeout'));},5000);
      this.#pending.set(id,{resolve,reject,timer});
      try { this.#ws.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})})); } catch(e) { clearTimeout(timer);this.#pending.delete(id);reject(e); }
    });
  }
  close(reason=Error('CDP closed')) {
    if(this.#closed)return;this.#closed=true;
    for(const p of this.#pending.values()){clearTimeout(p.timer);p.reject(reason);}this.#pending.clear();
    this.#ws.close();
  }
}
export async function inspectFixture(wire,{now=()=>performance.now(),engineEvidence='mock'}={}) {
  const start=now();let target;
  try {
    const version=await wire.request('Browser.getVersion');
    const filters=await wire.request('Kitesurf.setOutboundFilters',{allowRequestPattern:['^http://127[.]0[.]0[.]1:8788/fixture$'],allowResourceTypes:['Document']});
    if(filters.ok!==true)throw Error('Engine outbound filter refused');
    const created=await wire.request('Target.createTarget',{url:'about:blank'});target=created.targetId;
    if(typeof target!=='string'||!target)throw Error('Missing target ID');
    const {sessionId}=await wire.request('Target.attachToTarget',{targetId:target,flatten:true});
    if(typeof sessionId!=='string'||!sessionId)throw Error('Missing session ID');
    await wire.request('Page.enable',{},sessionId);
    const navigation=await wire.request('Page.navigate',{url:FIXTURE},sessionId);
    if(navigation.errorText)throw Error('Navigation failed');
    let observation;
    for(let i=0;i<20;i++){
      const {result,exceptionDetails}=await wire.request('Runtime.evaluate',{expression:fixedEval,returnByValue:true},sessionId);
      if(!exceptionDetails&&result?.value?.title==='Crust Surf fixture'&&result.value.text==='Crust SurfEvidence before action.'){observation=result.value;break;}
      await pause(50);
    }
    if(!observation)throw Error('Fixture output mismatch');
    return {schema:'crust/surf-fixture/v0',upstream_commit:UPSTREAM,engine_evidence:engineEvidence,reported_product:String(version.product||''),fixture_sha256:sha(BODY),observation_sha256:sha(JSON.stringify({title:observation.title,text:observation.text})),elapsed_ms:Math.round(now()-start),scope:'local synthetic fixture; no credentials, external browsing, arbitrary actions or formal proof'};
  } finally {
    try{if(target)await wire.request('Target.closeTarget',{targetId:target});} finally {wire.close();}
  }
}
