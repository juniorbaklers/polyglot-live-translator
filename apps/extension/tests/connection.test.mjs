import test from 'node:test';
import assert from 'node:assert/strict';
import {diagnoseEngine} from '../src/connection.ts';
const sockets=[];
class Socket extends EventTarget {
 static reply={type:'health.result',engine:'polyglot-local-free-v12',version:'1.25.0',busy:false};
 constructor(){super();this.sent=[];sockets.push(this);queueMicrotask(()=>this.dispatchEvent(new Event('open')));}
 send(raw){const value=JSON.parse(raw);this.sent.push(value);queueMicrotask(()=>this.dispatchEvent(new MessageEvent('message',{data:JSON.stringify(Socket.reply)})));}
 close(){this.dispatchEvent(new Event('close'));}
}
globalThis.WebSocket=Socket;
test('diagnostic sans capture, jeton ni association exclusive',async()=>{
 const result=await diagnoseEngine();assert.equal(result.ok,true);assert.equal(result.version,'1.25.0');
 assert.deepEqual(sockets.at(-1).sent,[{type:'health.request'}]);
});
test('ancien moteur expliqué au lieu de promettre une connexion',async()=>{
 Socket.reply={type:'error',message:'Association requise'};
 const result=await diagnoseEngine();assert.equal(result.ok,false);assert.match(result.message,/Moteur ancien/);
});
test('moteur occupé reste connecté et ne perd pas la session',async()=>{
 Socket.reply={type:'health.result',engine:'polyglot-local-free-v12',version:'1.25.0',busy:true};
 const result=await diagnoseEngine();assert.equal(result.ok,true);assert.equal(result.busy,true);
});
