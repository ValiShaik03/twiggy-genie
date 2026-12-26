import test from "node:test";
import assert from "node:assert/strict";
import { waitForBackend } from "../src/readiness.js";

const healthy = () => new Response(JSON.stringify({status:"ok",database:"connected"}));
const fast = {timeoutMs:1000, attemptMs:100, intervalMs:1};
test("healthy backend immediately allows auth; probe is anonymous read-only", async () => {
  let calls=0;
  assert.equal(await waitForBackend({...fast,fetchImpl:async (url,options)=>{
    calls++;assert.ok(url.endsWith("/api/health"));assert.equal(options.method,"GET");
    assert.equal(options.credentials,"omit");assert.equal(options.cache,"no-store");
    assert.equal(options.body,undefined);assert.equal(options.headers,undefined);
    return healthy();
  }}),true);
  assert.equal(calls,1);
});
test("startup gateway errors, HTML, and disconnected DB do not count as ready", async () => {
  let calls=0;
  const responses=[()=>{throw Error("network")},()=>new Response("starting",{status:503}),
    ()=>new Response("<html>Starting</html>"),
    ()=>new Response(JSON.stringify({status:"ok",database:"disconnected"})),healthy];
  assert.equal(await waitForBackend({...fast,fetchImpl:async()=>responses[calls++]()}),true);
  assert.equal(calls,5);
});
test("unreachable service stops at deadline, rather than polling forever", async () => {
  let calls=0;
  assert.equal(await waitForBackend({timeoutMs:30,attemptMs:10,intervalMs:5,
    fetchImpl:async()=>{calls++;return new Response("",{status:503});}}),false);
  assert.ok(calls>=1);
});
test("hung request is aborted and a later attempt can succeed", async () => {
  let calls=0, aborted=false;
  assert.equal(await waitForBackend({...fast,attemptMs:15,fetchImpl:async (url,{signal})=>{
    if(++calls>1)return healthy();
    return new Promise((resolve,reject)=>signal.addEventListener("abort",()=>{
      aborted=true;reject(Error("aborted"));
    },{once:true}));
  }}),true);
  assert.equal(aborted,true);assert.equal(calls,2);
});
test("unmount abort stops all later probes", async () => {
  const controller=new AbortController();let calls=0;
  assert.equal(await waitForBackend({...fast,signal:controller.signal,fetchImpl:async()=>{
    calls++;controller.abort();return healthy();
  }}),false);
  assert.equal(calls,1);
});
