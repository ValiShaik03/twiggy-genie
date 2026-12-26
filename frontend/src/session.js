// The controller owns a single authenticated, in-memory browser session.
// The API boundary is injectable for deterministic tests.
export const TERMINAL = new Set(["DELIVERED", "CANCELLED"]);
export const DIETS = {veg:"Vegetarian", jain:"Jain", eggetarian:"Eggetarian", nonveg:"Non-vegetarian"};
export const CITIES = ["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"];
const affirmative = new Set(["yes","yes please","confirm","confirmed","yes confirm","yes place the order","yes i confirm","place the order"]);
const normalized = text => text.toLowerCase().trim().replace(/\s+/g," ").replace(/[.!?]+$/,"").trim();
export function paise(value) {
  const match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(String(value));
  if (!match) return null;
  return (BigInt(match[2])*100n + BigInt((match[3] || "").padEnd(2,"0"))) * (match[1] ? -1n : 1n);
}
export function money(value) {
  const cents = paise(value);
  if (cents === null) return "Unavailable";
  const abs = cents < 0n ? -cents : cents;
  return (cents < 0n ? "−" : "") + "₹" + (abs/100n).toLocaleString("en-IN") + "." + String(abs%100n).padStart(2,"0");
}
export function remaining(cart) {
  const budget = paise(cart?.budget_limit), total = paise(cart?.total);
  if (budget === null || total === null) return null;
  const diff=budget-total, abs=diff<0n?-diff:diff;
  return (diff<0n?"-":"")+String(abs/100n)+"."+String(abs%100n).padStart(2,"0");
}
export function validPreview(state, now=Date.now()) {
  const p=state.preview, c=state.cart, snapshot=p?.cart;
  return Boolean(["first","high_second"].includes(state.pending) && p?.confirmation_id &&
    Number.isFinite(Date.parse(p.expires_at)) && Date.parse(p.expires_at)>now &&
    c && !state.cartStale && snapshot && c.cart_id===snapshot.cart_id && c.revision===snapshot.revision &&
    c.total===snapshot.total && c.budget_limit===snapshot.budget_limit &&
    JSON.stringify(c.items)===JSON.stringify(snapshot.items) &&
    !c.violations?.length && !snapshot.violations?.length &&
    (state.pending!=="high_second" || p.requires_additional_confirmation===true));
}
export function makeRequest(message, conversationId, uuid=()=>crypto.randomUUID()) {
  return Object.freeze({message:message.trim(),request_id:uuid(),...(conversationId?{conversation_id:conversationId}:{})});
}
export function profilePayload(form) {
  return {city:form.city,address:form.address.trim(),diet:form.diet,
    allergens:form.allergens.split(",").map(a=>a.trim()).filter(Boolean),budget:Number(form.budget)};
  // Omit coordinates: the existing PUT preserves them iff address and city match.
}
export function createSession({api,token,profile,onExpired,uuid=()=>crypto.randomUUID()}) {
  let state={profile,cart:null,cartStale:true,conversationId:null,messages:[],pending:"none",
    preview:null,orders:[],selectedOrder:null,ordersLoaded:false,ordersLoading:false,ordersError:"",busy:false,error:"",retry:null,reconciled:false,profileUncertain:false};
  let alive=true, locked=false, tracking=false, trackingVersion=0;
  const listeners=new Set();
  const patch=update=>{if(!alive)return;state={...state,...update};listeners.forEach(fn=>fn());};
  const call=(path,method="GET",data)=>{
    if(!alive) return Promise.reject(new Error("Session closed."));
    return api(path,method,data,token);
  };
  const clearApproval=()=>({pending:"none",preview:null});
  const handle=error=>{
    if(!alive)return;
    if(error.status===401){dispose();onExpired();return;}
    patch({error:error.message || "Request failed."});
  };
  function dispose(){
    alive=false;token="";profile=null;listeners.clear();
    state={profile:{city:"",diet:"",allergens:[],budget:0},cart:null,cartStale:true,conversationId:null,messages:[],pending:"none",preview:null,orders:[],selectedOrder:null,ordersLoaded:false,ordersLoading:false,ordersError:"",busy:false,error:"",retry:null,reconciled:false,profileUncertain:false};
  }
  function start(){
    if(!alive || locked)return false;
    locked=true;trackingVersion++;
    patch({busy:true,error:""});return true;
  }
  function finish(){locked=false;patch({busy:false});}
  async function readCart(){
    const cart=await call("/api/cart");
    if(!cart || !Array.isArray(cart.items))throw new Error("Cart is unavailable.");
    patch({cart,cartStale:false,...(state.preview && !validPreview({...state,cart,cartStale:false})?clearApproval():{})});
    return cart;
  }
  function putOrder(order){
    if(!alive || !order?.order_id)return;
    patch({orders:[order,...state.orders.filter(o=>o.order_id!==order.order_id)],selectedOrder:order.order_id});
  }
  async function readOrders(){
    if(!alive)return false;
    patch({ordersLoading:true,ordersError:""});
    try{
      const orders=await call("/api/orders");
      if(!alive)return false;
      if(!Array.isArray(orders)||orders.some(o=>!o?.order_id||!Array.isArray(o.items)))throw new Error("Invalid order history.");
      patch({orders,ordersLoaded:true,selectedOrder:orders.some(o=>o.order_id===state.selectedOrder)?state.selectedOrder:orders[0]?.order_id??null});
      return true;
    }catch(e){
      if(alive&&e.status===401)handle(e);
      else patch({ordersError:"Could not load order history. Try refreshing."});
      return false;
    }finally{patch({ordersLoading:false});}
  }
  async function refreshOrders(){
    if(!start())return false;
    try{return await readOrders();}finally{finish();}
  }
  async function refresh(){
    if(!start())return false;
    try{
      let cartOk=false;
      try{
        if(state.profileUncertain){
          const profile=await call("/api/profile");
          patch({profile,profileUncertain:false,...clearApproval()});
        }
        await readCart();
        cartOk=alive;
      }catch(e){patch({cartStale:true,...clearApproval()});handle(e);}
      const ordersOk=await readOrders();
      if(!alive)return false;
      if(state.retry)patch({reconciled:cartOk&&ordersOk});
      return cartOk&&ordersOk;
    }finally{finish();}
  }
  async function execute(body, retrying=false){
    if(!start())return false;
    patch({...clearApproval(),retry:null,reconciled:false});
    if(!retrying)patch({messages:[...state.messages,{role:"user",text:body.message,id:body.request_id}]});
    try{
      const r=await call("/api/chat","POST",body);
      if(!alive)return false;
      if(r.request_id!==body.request_id || !r.conversation_id || typeof r.assistant_message!=="string")throw new Error("Unexpected chat response. Outcome may be uncertain.");
      patch({conversationId:r.conversation_id,messages:[...state.messages,{role:"assistant",text:r.assistant_message,id:body.request_id+"-reply",trace:r.tool_trace,usage:r.usage,latency:r.latency_ms}],
        cart:r.cart ?? state.cart,cartStale:r.cart==null,pending:r.cart==null?"none":r.pending_confirmation,preview:r.cart==null?null:r.preview});
      if(r.order?.order_id)putOrder(r.order);
      if(!r.cart || retrying){
        try{await readCart();}catch(e){patch({cartStale:true,...clearApproval()});handle(e);}
      }
      if(!alive)return false;
      if(!validPreview(state))patch({...clearApproval(),...(state.preview?{error:"Preview expired or no longer matches the cart. Review the cart to obtain a fresh preview."}:{})});
      const uncertain=(r.tool_trace||[]).some(t=>!t.ok && /timed out|uncertain|connection|network/i.test(t.error||""));
      if(uncertain)patch({error:"A tool outcome may be uncertain. Inspect the cart and known orders before another action.",retry:body,reconciled:false,...clearApproval()});
      return true;
    }catch(e){
      if(!alive)return false;
      if(e.status===401){handle(e);return false;}
      // 404/422 explicitly reject this input; all other failures may need recovery.
      if(e.status===404 || e.status===422){
        patch({error:e.message,...(e.status===404?{conversationId:null}:{}),cartStale:true,...clearApproval()});
      }else{
        patch({retry:body,reconciled:false,cartStale:true,error:(e.message||"Chat request failed.")+" Outcome may be uncertain. Retry the same request or reconcile before continuing.",...clearApproval()});
      }
      return false;
    }finally{finish();}
  }
  async function send(message){
    if(!alive || locked || state.retry || state.profileUncertain)return false;
    const text=message.trim();
    if(!text || text.length>2000)return false;
    if(affirmative.has(normalized(text)) && !validPreview(state)){
      patch({error:"No current valid approval. Review your cart to obtain a fresh preview.",...clearApproval()});return false;
    }
    let body;
    try{body=makeRequest(text,state.conversationId,uuid);}
    catch{patch({error:"Secure request IDs are unavailable. Use localhost or HTTPS."});return false;}
    return execute(body);
  }
  async function retry(){
    if(!alive || locked || !state.retry)return false;
    return execute(state.retry,true);
  }
  function resumeAfterInspection(){
    if(!alive || locked || !state.retry || !state.reconciled || state.cartStale)return false;
    // A new conversation cannot inherit a possibly stale confirmation.
    patch({retry:null,reconciled:false,conversationId:null,...clearApproval(),error:"Started a fresh conversation. A prior uncertain order may still exist; track it by its ID if known."});
    return true;
  }
  async function saveProfile(payload){
    if(!alive || state.retry || !start())return false;
    patch({...clearApproval(),conversationId:null});
    try{
      const profile=await call("/api/profile","PUT",payload);
      if(!alive)return false;
      patch({profile,profileUncertain:false,cartStale:true});
      await readCart();return alive;
    }catch(e){
      // A lost response could follow a successful profile write.
      patch({profileUncertain:true,cartStale:true,...clearApproval()});handle(e);return false;
    }finally{finish();}
  }
  async function track(id=state.selectedOrder){
    if(!alive || locked || tracking || !state.orders.some(o=>o.order_id===id))return false;
    tracking=true;const version=trackingVersion;
    try{
      const order=await call("/api/orders/"+encodeURIComponent(id));
      if(!alive || version!==trackingVersion || order.order_id!==id)return false;
      patch({orders:state.orders.map(o=>o.order_id===id?order:o)});return true;
    }catch(e){if(alive && version===trackingVersion)handle(e);return false;}
    finally{tracking=false;}
  }
  const selectOrder=id=>{if(!alive || !state.orders.some(o=>o.order_id===id))return;patch({selectedOrder:id});};
  // Read-only browsing uses the same token and cannot mutate session/cart.
  async function browse(path){
    try{return await call(path);}catch(e){if(alive && e.status===401)handle(e);throw e;}
  }
  return {getSnapshot:()=>state,subscribe:fn=>{listeners.add(fn);return()=>listeners.delete(fn);},
    dispose,refresh,refreshOrders,send,retry,resumeAfterInspection,saveProfile,track,selectOrder,browse};
}
