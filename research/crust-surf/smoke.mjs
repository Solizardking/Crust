// SPDX-License-Identifier: Apache-2.0
import {createServer} from 'node:http';
import {BODY, ENDPOINT, FIXTURE, Wire, validateEndpoint, inspectFixture} from './surf.mjs';
const server=createServer((req,res)=>{
  if(req.method!=='GET'||req.url!=='/fixture') {res.writeHead(404);res.end();return;}
  res.writeHead(200,{'content-type':'text/html; charset=utf-8','content-security-policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",'cache-control':'no-store'});res.end(BODY);
});
try {
 await new Promise((ok,fail)=>{server.once('error',fail);server.listen(8788,'127.0.0.1',ok);});
 const ws=new WebSocket(validateEndpoint(ENDPOINT));
 try {
   await new Promise((ok,fail)=>{const timer=setTimeout(()=>fail(Error('Engine connect timeout')),5000);ws.addEventListener('open',()=>{clearTimeout(timer);ok();},{once:true});ws.addEventListener('error',()=>{clearTimeout(timer);fail(Error('Engine unavailable'));},{once:true});});
   console.log(JSON.stringify(await inspectFixture(new Wire(ws),{engineEvidence:'actual-loopback-cdp-fixture'}),null,2));
 } finally { ws.close(); }
} finally {server.close();}
