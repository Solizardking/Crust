// SPDX-License-Identifier: Apache-2.0
import test from 'node:test';import assert from 'node:assert/strict';
import {Wire,validateEndpoint,ENDPOINT,FIXTURE,inspectFixture} from './surf.mjs';
class Mock extends EventTarget {
  calls=[];closed=false;
  constructor({badFilter=false,badDom=false,broken=false}={}){super();Object.assign(this,{badFilter,badDom,broken});}
  send(raw){const q=JSON.parse(raw);this.calls.push(q);const results={'Browser.getVersion':{product:'synthetic mock'},'Kitesurf.setOutboundFilters':{ok:!this.badFilter},'Target.createTarget':{targetId:'t'},'Target.attachToTarget':{sessionId:'s'},'Page.enable':{},'Page.navigate':{},'Runtime.evaluate':{result:{value:{title:'Crust Surf fixture',text:this.badDom?'wrong':'Crust SurfEvidence before action.'}}},'Target.closeTarget':{success:true}};
    queueMicrotask(()=>this.dispatchEvent(new MessageEvent('message',{data:this.broken?'[':JSON.stringify({id:q.id,result:results[q.method]})})));
  }
  close(){this.closed=true;}
}
test('loopback CDP endpoint only',()=>{assert.equal(validateEndpoint(ENDPOINT),ENDPOINT);for(const u of ['wss://example.com','ws://127.0.0.1:8787/devtools/page','ws://localhost:8787/devtools/browser','ws://user@127.0.0.1:8787/devtools/browser'])assert.throws(()=>validateEndpoint(u));});
test('fixture receipt and bounded commands',async()=>{const sock=new Mock();const receipt=await inspectFixture(new Wire(sock),{now:()=>0});assert.equal(receipt.engine_evidence,'mock');assert.equal(receipt.elapsed_ms,0);assert.match(receipt.fixture_sha256,/^[0-9a-f]{64}$/);assert.equal(sock.calls.find(x=>x.method==='Page.navigate').params.url,FIXTURE);assert.ok(sock.closed);assert.equal(sock.calls.at(-1).method,'Target.closeTarget');});
test('reject arbitrary navigate, JS, and input',()=>{const wire=new Wire(new Mock());assert.throws(()=>wire.request('Page.navigate',{url:'https://example.com'}));assert.throws(()=>wire.request('Runtime.evaluate',{expression:'fetch("https://example.com")'}));assert.throws(()=>wire.request('Input.insertText',{text:'x'}));assert.throws(()=>wire.request('Target.createTarget',{url:'https://example.com'}));assert.throws(()=>wire.request('Kitesurf.setOutboundFilters',{allowRequestPattern:['.*']}));wire.close();});
test('fails closed if egress filter not accepted',async()=>{const sock=new Mock({badFilter:true});await assert.rejects(inspectFixture(new Wire(sock)),/filter refused/);assert.ok(!sock.calls.some(x=>x.method==='Page.navigate'));assert.ok(sock.closed);});
test('DOM mismatch is not a receipt',async()=>{const sock=new Mock({badDom:true});await assert.rejects(inspectFixture(new Wire(sock)),/mismatch/);assert.ok(sock.closed);});
test('malformed protocol message closes connection',async()=>{const sock=new Mock({broken:true});await assert.rejects(inspectFixture(new Wire(sock)));assert.ok(sock.closed);});
