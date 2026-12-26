import test from "node:test";
import assert from "node:assert/strict";
import {createSession,makeRequest,money,remaining,validPreview,profilePayload} from "../src/session.js";
import {ApiError} from "../src/api.js";
const profile={email:"test@example.invalid",city:"Hyderabad",diet:"veg",allergens:["peanut"],budget:500,address:"Test only"};
const makeCart=(revision=1,total="228.00",budget="500")=>({cart_id:"cart",revision,budget_limit:budget,budget_source:"profile_default",total,eta_minutes:31,items:[{dish_id:"D0001",quantity:1,line_total:total}],violations:[]});
const preview=cart=>({confirmation_id:"test-preview",cart,expires_at:new Date(Date.now()+300000).toISOString(),requires_additional_confirmation:Number(cart.total)>2000});
const reply=(body,cart,extra={})=>({request_id:body.request_id,conversation_id:body.conversation_id||"conversation",assistant_message:"Test fixture response",cart,pending_confirmation:"none",preview:null,order:null,tool_trace:[],...extra});
function fixture(handler=async body=>reply(body,makeCart())){
  const requests=[];let seq=0,expired=0,cart=makeCart();
  const session=createSession({profile,token:"test-token",onExpired:()=>expired++,uuid:()=>String(++seq),api:async(path,method,body,token)=>{
    assert.equal(token,"test-token");
    requests.push({path,method,body});
    if(path==="/api/chat")return handler(body);
    if(path==="/api/cart")return cart;
    if(path==="/api/orders")return [];
    if(path==="/api/profile")return {...profile,...body};
    throw new Error("unexpected path");
  }});
  return {session,requests,get expired(){return expired;},setCart:c=>cart=c};
}
test("money and remaining are exact decimal display operations",()=>{
  assert.equal(money("2058.00"),"₹2,058.00");assert.equal(money("0.1"),"₹0.10");
  assert.equal(remaining(makeCart(1,"456.99","500")),"43.01");
  assert.equal(remaining(makeCart(1,"501.01","500")),"-1.01");
  assert.equal(money(null),"Unavailable");
});
test("request immutable; first omits conversation ID",()=>{
  const body=makeRequest("  hello ",null,()=>"id");assert.deepEqual(body,{message:"hello",request_id:"id"});
  assert.ok(Object.isFrozen(body));
});
test("successful chat keeps server conversation, actual cart and history",async()=>{
  const {session,requests}=fixture();await session.refresh();await session.send("hello");await session.send("add D0001");
  const turns=requests.filter(r=>r.path==="/api/chat").map(r=>r.body);
  assert.equal(turns[1].conversation_id,"conversation");assert.notEqual(turns[0].request_id,turns[1].request_id);
  assert.equal(session.getSnapshot().messages.length,4);assert.equal(session.getSnapshot().cart.total,"228.00");
});
test("duplicate click cannot send a second request",async()=>{
  let resolve;const {session,requests}=fixture(body=>new Promise(r=>{resolve=()=>r(reply(body,makeCart()));}));
  const pending=session.send("add D0001");assert.equal(await session.send("add D0001"),false);
  resolve();await pending;assert.equal(requests.length,1);
});
test("uncertain retry reuses exact body, no duplicate user history",async()=>{
  let n=0;const {session,requests}=fixture(async body=>{if(n++===0)throw new ApiError(503,"Unavailable");return reply(body,makeCart());});
  await session.send("add D0001");assert.ok(session.getSnapshot().retry);assert.equal(await session.send("yes"),false);
  await session.retry();assert.strictEqual(requests[0].body,requests[1].body);assert.equal(session.getSnapshot().messages.length,2);
});
test("null cart retains stale data until a real refresh; cannot confirm",async()=>{
  let f;f=fixture(async body=>{f.setCart(null);return reply(body,null);});await f.session.refresh();await f.session.send("cart");
  assert.equal(f.session.getSnapshot().cart.total,"228.00");assert.equal(f.session.getSnapshot().cartStale,true);
  assert.equal(await f.session.send("yes"),false);
});
test("normal approval requires an explicit second user turn",async()=>{
  const c=makeCart(),p=preview(c);const f=fixture(async body=>body.message==="order this"?reply(body,c,{pending_confirmation:"first",preview:p}):reply(body,{...c,total:"0.00",items:[]},{order:{order_id:"order",status:"PLACED"}}));
  assert.equal(await f.session.send("yes"),false);await f.session.send("order this");assert.equal(f.session.getSnapshot().orders.length,0);
  assert.equal(validPreview(f.session.getSnapshot()),true);await f.session.send("yes");assert.equal(f.session.getSnapshot().orders[0].order_id,"order");
});
test("high-value confirmation requires two distinct requests; first has no order",async()=>{
  const c=makeCart(1,"2058.00","3000"),p=preview(c);let stage=0;
  const f=fixture(async body=>{stage++;return stage===1?reply(body,c,{pending_confirmation:"first",preview:p}):stage===2?reply(body,c,{pending_confirmation:"high_second",preview:p}):reply(body,{...c,total:"0.00",items:[]},{order:{order_id:"order"}});});
  await f.session.send("order this");await f.session.send("yes");assert.equal(f.session.getSnapshot().orders.length,0);
  assert.equal(f.session.getSnapshot().pending,"high_second");await f.session.send("yes");assert.equal(f.session.getSnapshot().orders.length,1);
  assert.equal(new Set(f.requests.map(r=>r.body.request_id)).size,3);
});
test("expired, cart-changed and stale previews never enable confirmation",async()=>{
  const c=makeCart(),p=preview(c),f=fixture(async body=>reply(body,c,{pending_confirmation:"first",preview:p}));
  await f.session.send("order this");assert.equal(validPreview(f.session.getSnapshot(),Date.parse(p.expires_at)),false);
  f.setCart(makeCart(2));await f.session.refresh();assert.equal(f.session.getSnapshot().preview,null);
  assert.equal(await f.session.send("yes"),false);
});
test("profile save invalidates approval and starts new conversation",async()=>{
  const c=makeCart(),p=preview(c),f=fixture(async body=>reply(body,c,{pending_confirmation:"first",preview:p}));
  await f.session.send("order this");await f.session.saveProfile({budget:300});
  assert.equal(f.session.getSnapshot().preview,null);assert.equal(f.session.getSnapshot().conversationId,null);
  assert.equal(await f.session.send("yes"),false);
  assert.deepEqual(profilePayload({...profile,allergens:"peanut, dairy",delivery_lat:1,delivery_lng:2}),{city:"Hyderabad",address:"Test only",diet:"veg",allergens:["peanut","dairy"],budget:500});
});
test("401 expires session; late old session output does not publish",async()=>{
  const f=fixture(async()=>{throw new ApiError(401,"Expired");});await f.session.send("cart");assert.equal(f.expired,1);
  let resolve;const old=fixture(body=>new Promise(r=>{resolve=()=>r(reply(body,makeCart()));}));let publications=0;
  old.session.subscribe(()=>publications++);const run=old.session.send("cart");old.session.dispose();const count=publications;
  resolve();await run;assert.equal(publications,count);assert.equal(old.session.getSnapshot().messages.length,0);
});
test("recovery requires real cart reconciliation and abandons old conversation",async()=>{
  const f=fixture(async()=>{throw new ApiError(409,"Request outcome uncertain");});await f.session.send("cart");
  assert.equal(f.session.resumeAfterInspection(),false);await f.session.refresh();assert.equal(f.session.resumeAfterInspection(),true);
  assert.equal(f.session.getSnapshot().retry,null);assert.equal(f.session.getSnapshot().conversationId,null);
});
test("422 input rejection and 404 conversation reset do not silently retry",async()=>{
  for(const code of [422,404]){
    const f=fixture(async()=>{throw new ApiError(code,"Rejected");});await f.session.send("cart");
    assert.equal(f.session.getSnapshot().retry,null);assert.equal(f.requests.length,1);assert.equal(f.session.getSnapshot().cartStale,true);
  }
});
test("profile failure requires reconciliation, and 429 retains exact retry",async()=>{
  const f=fixture(async()=>{throw new ApiError(429,"Rate limited");});await f.session.send("cart");assert.ok(f.session.getSnapshot().retry);
  assert.equal(await f.session.saveProfile({budget:100}),false);
});

const savedOrder=(id,status="DELIVERED")=>({order_id:id,status,items:[],total:"228.00"});
test("login refresh automatically retrieves only the authenticated account's saved orders",async()=>{
  const orders=[savedOrder("recent"),savedOrder("older","CANCELLED")];
  const calls=[];
  const makeSession=(token)=>createSession({profile,token,onExpired:()=>{},api:async(path,method,body,auth)=>{
    calls.push([path,method,auth]);
    if(path==="/api/cart")return makeCart();
    if(path==="/api/orders")return auth==="owner"?orders:[];
    throw new Error("unexpected path");
  }});
  const first=makeSession("owner");await first.refresh();
  assert.deepEqual(first.getSnapshot().orders,orders);
  assert.equal(first.getSnapshot().selectedOrder,"recent");
  first.selectOrder("older");await first.refreshOrders();
  assert.equal(first.getSnapshot().selectedOrder,"older");
  first.dispose();assert.deepEqual(first.getSnapshot().orders,[]);
  const second=makeSession("other");await second.refresh();
  assert.deepEqual(second.getSnapshot().orders,[]);
  assert.equal(second.getSnapshot().ordersLoaded,true);
  assert.ok(calls.every(([,method])=>method==="GET"));
});
test("history error does not pretend there are no orders; retry succeeds",async()=>{
  let fail=true;
  const session=createSession({profile,token:"test",onExpired:()=>{},api:async path=>{
    if(path==="/api/cart")return makeCart();
    if(fail)throw new ApiError(503,"Unavailable");
    return [savedOrder("saved")];
  }});
  assert.equal(await session.refresh(),false);
  assert.equal(session.getSnapshot().cartStale,false);
  assert.equal(session.getSnapshot().ordersLoaded,false);
  assert.ok(session.getSnapshot().ordersError);
  fail=false;assert.equal(await session.refreshOrders(),true);
  assert.equal(session.getSnapshot().selectedOrder,"saved");
  assert.equal(session.getSnapshot().ordersError,"");
});
test("late history cannot publish after logout",async()=>{
  let resolve;
  const session=createSession({profile,token:"owner",onExpired:()=>{},api:()=>new Promise(r=>resolve=r)});
  const pending=session.refreshOrders();session.dispose();resolve([savedOrder("private")]);
  assert.equal(await pending,false);
  assert.deepEqual(session.getSnapshot().orders,[]);
});
test("history 401 ends the current session",async()=>{
  let expired=0;
  const session=createSession({profile,token:"test",onExpired:()=>expired++,api:async()=>{throw new ApiError(401,"Expired");}});
  assert.equal(await session.refreshOrders(),false);
  assert.equal(expired,1);
  assert.deepEqual(session.getSnapshot().orders,[]);
});
