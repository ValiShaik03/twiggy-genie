import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api } from "./api.js";
import { waitForBackend } from "./readiness.js";
import { CITIES, DIETS, createSession, money, remaining, profilePayload, validPreview, TERMINAL } from "./session.js";

const initial = {email:"",password:"",city:"Hyderabad",address:"",diet:"veg",allergens:"",budget:500};
const prompts = ["Find spicy vegetarian biryani under ₹300","Find Jain food within 30 minutes","Show affordable dinners near me"];
const iconPaths={spark:"M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6L12 2z",cart:"M3 4h2l2 11h12l2-8H6 M9 20h.01 M18 20h.01",pin:"M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0z M12 10h.01",chat:"M4 4h16v13H9l-5 4z",search:"M15 15l5 5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z",send:"M3 3l18 9-18 9 4-9-4-9z M7 12h14",clock:"M12 6v6l4 2 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z",check:"M5 12l4 4L19 6",menu:"M4 6h16M4 12h16M4 18h16",user:"M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21v-2a8 8 0 0 1 16 0v2",arrow:"M4 12h15m-6-6 6 6-6 6"};
function Icon({name,size=20}) {return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill={name==="spark"?"currentColor":"none"} stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={iconPaths[name]}/></svg>;}
function Brand(){return <div className="brand"><span className="brandmark"><Icon name="spark" size={23}/></span><span>Twiggy <b>Genie</b></span></div>;}
function ProfileFields({form,change,disabled}){
  return <fieldset disabled={disabled} className="fields">
    <label>City<select name="city" value={form.city} onChange={change}>{CITIES.map(city=><option key={city}>{city}</option>)}</select></label>
    <label>Delivery address<input name="address" value={form.address} onChange={change} required maxLength={500} autoComplete="street-address"/></label>
    <div className="field-row"><label>Diet<select name="diet" value={form.diet} onChange={change}>{Object.entries(DIETS).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
    <label>Default budget (₹)<input name="budget" type="number" min="1" max="2147483647" step="1" value={form.budget} onChange={change} required/></label></div>
    <label>Allergens (comma separated)<input name="allergens" value={form.allergens} onChange={change} placeholder="peanut, dairy"/></label>
  </fieldset>;
}
function Auth({onLogin,notice}){
  const [mode,setMode]=useState("login"),[form,setForm]=useState(initial),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const locked=useRef(false), healthController=useRef(null), readyAt=useRef(0);
  const [readiness,setReadiness]=useState("checking"),[checkVersion,setCheckVersion]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    healthController.current=controller;
    setReadiness("checking");
    waitForBackend({signal:controller.signal}).then(ready=>{
      if(controller.signal.aborted)return;
      readyAt.current=ready?Date.now():0;
      setReadiness(ready?"ready":"unavailable");
    });
    return()=>{controller.abort();healthController.current?.abort();};
  },[checkVersion]);
  function change(e){setForm(old=>({...old,[e.target.name]:e.target.value}));}
  async function submit(e){
    e.preventDefault();if(locked.current||readiness!=="ready")return;locked.current=true;setError("");setBusy(true);
    let authSent=false;
    try{
      // Recheck if the user has left the form open. Never retry a POST automatically.
      if(Date.now()-readyAt.current>30000){
        const controller=new AbortController();
        healthController.current=controller;
        setReadiness("checking");
        const ready=await waitForBackend({signal:controller.signal});
        if(controller.signal.aborted)return;
        readyAt.current=ready?Date.now():0;
        setReadiness(ready?"ready":"unavailable");
        if(!ready)return;
      }
      const credentials={email:form.email,password:form.password};
      authSent=true;
      const result=await api("/api/auth/"+mode,"POST",mode==="signup"?{...credentials,...profilePayload(form)}:credentials);
      const profile=await api("/api/profile","GET",undefined,result.token);
      onLogin(result.token,profile);
    }catch(e){
      if(e.status===0||e.status>=500){
        setError("Could not finish "+(mode==="signup"?"account creation. If your account was created, try logging in instead.":"login. Please try again.")+" Check the connection and try manually.");
        readyAt.current=0;
        setReadiness("unavailable");
      }else setError(e.message);
    }
    finally{locked.current=false;setBusy(false);if(authSent)setForm(f=>({...f,password:""}));}
  }
  return <main className="auth-shell"><header className="auth-header"><Brand/><span className="simulation"><span/> Simulated orders only</span></header>
    <div className="auth-grid"><section className="intro">
      <div className="intro-art" aria-hidden="true"><div className="plate"><span className="plate-ring"/><Icon name="spark" size={70}/></div><div className="floating-card"><Icon name="chat"/><span>Find something delicious.</span></div><div className="floating-card second"><Icon name="check"/><span>Your preferences, respected.</span></div></div>
      <h1>Good food. <br/>Less searching.</h1><p>Tell Genie what you’re craving. Discover dishes that match your preferences, review your cart, and place a simulated order in a conversation.</p>
      <div className="intro-features"><span><Icon name="check" size={18}/> Real competition catalogue</span><span><Icon name="check" size={18}/> You approve every order</span></div>
    </section><section className="auth-card"><h2>{mode==="login"?"Welcome back":"Create your account"}</h2><p className="muted">{mode==="login"?"Sign in to start ordering with Genie.":"Set your preferences for personalized dish discovery."}</p>
      {notice&&<p className="notice" role="status">{notice}</p>}
      <form onSubmit={submit}>
        <label>Email<input name="email" type="email" value={form.email} onChange={change} required autoComplete="email" disabled={busy}/></label>
        <label>Password<input name="password" type="password" value={form.password} onChange={change} minLength={mode==="signup"?10:1} maxLength={128} autoComplete={mode==="signup"?"new-password":"current-password"} required disabled={busy}/></label>
        {mode==="signup"&&<ProfileFields form={form} change={change} disabled={busy}/>}
        {readiness==="checking"&&<p className="notice" role="status">Connecting to Genie. If the server is waking up, this can take up to 90 seconds.</p>}
        {readiness==="unavailable"&&<div className="notice"><p role="status">Genie is not reachable yet. Check your connection and retry.</p><button type="button" className="secondary" disabled={busy} onClick={()=>{setError("");setCheckVersion(v=>v+1);setReadiness("checking");}}>Retry connection</button></div>}
        {error&&<p role="alert" className="error">{error}</p>}
        <button className="primary wide" disabled={busy||readiness!=="ready"}>{busy?"Please wait…":mode==="login"?"Log in":"Create account"} <Icon name="arrow" size={17}/></button>
      </form>
      <button className="text-button" disabled={busy} onClick={()=>{setMode(mode==="login"?"signup":"login");setError("");setForm(f=>({...f,password:""}));}}>{mode==="login"?"New here? Create an account":"Already registered? Log in"}</button>
    </section></div></main>;
}
function ProfileEditor({profile,session,state,onClose}){
  const [form,setForm]=useState({...profile,allergens:profile.allergens.join(", ")});
  const change=e=>setForm(f=>({...f,[e.target.name]:e.target.value}));
  return <section className="profile-editor panel"><div className="panel-heading"><div><h2>Ordering profile</h2><p className="muted">These preferences are enforced by the backend.</p></div><button className="secondary" onClick={onClose}>Back to chat</button></div>
    <form onSubmit={async e=>{e.preventDefault();if(await session.saveProfile(profilePayload(form)))onClose();}}>
      <p className="muted">{profile.email}</p><ProfileFields form={form} change={change} disabled={state.busy||!!state.retry||state.profileUncertain}/>
      {profile.delivery_lat!=null&&<p className="muted">Saved delivery coordinates will be retained if your address and city are unchanged.</p>}
      <button className="primary" disabled={state.busy||!!state.retry||state.profileUncertain}>{state.busy?"Saving…":"Save profile"}</button>
    </form></section>;
}
function Trace({message}){
  if(!message.trace?.length && message.latency==null)return null;
  return <details className="trace"><summary>Tool activity · {message.latency==null?"Latency unavailable":(message.latency/1000).toFixed(2)+" s"}</summary>
    <ul>{message.trace?.map((t,i)=><li key={i}><span className={t.ok?"ok":"error"}>{t.ok?"Done":"Error"}</span> {t.name} · {t.latency_ms} ms {t.error&&<span className="error"> — {t.error}</span>}</li>)}</ul>
    <p>{message.usage?.reported?<>Input {message.usage.input_tokens} · Output {message.usage.output_tokens} tokens</>:"Token usage not reported"} · {message.usage?.estimated_cost_usd==null?"Cost unavailable":String(message.usage.estimated_cost_usd)+" USD"}</p>
  </details>;
}
// Only the backend's deterministic catalogue reply has selectable rows.
// Do not parse arbitrary user text or execute catalogue-provided instructions.
export function catalogueRows(text){
  if(!text.startsWith("Catalogue matches:\n"))return null;
  const lines=text.split("\n"), tail=lines.at(-1);
  const rows=lines.slice(1,-1).map(line=>{
    const m=/^(.+) \((D\d{4}), (R\d{3})\) — ₹(\d+(?:\.\d{1,2})?), (veg|egg|nonveg), spice (\d)\/5, rating (\d+(?:\.\d+)?), allergens: (.+), estimated ETA (\d+) min\.$/.exec(line);
    return m?{name:m[1],dish_id:m[2],restaurant_id:m[3],price:m[4],veg_type:m[5],spice_level:m[6],rating:m[7],allergens:m[8],eta_minutes:m[9]}:null;
  });
  return rows.length && rows.every(Boolean)?{rows,tail,swap:tail.startsWith("To replace")}:null;
}
function DishCard({dish,action,label,disabled}){
  const allergens=Array.isArray(dish.allergens)?dish.allergens.join(", ")||"none listed":dish.allergens;
  return <article className="dish-card"><div className="dish-top"><span className={"diet-dot "+(dish.veg_type==="veg"?"veg":dish.veg_type==="egg"?"egg":"nonveg")} title={dish.veg_type}/><span className="dish-code">{dish.dish_id} · {dish.restaurant_id}</span><span className="rating">★ {dish.rating}</span></div>
    <h3>{dish.name}</h3><div className="dish-meta"><span>{dish.veg_type} {dish.jain_friendly?"· Jain friendly":""}</span><span>Spice {dish.spice_level}/5</span></div><p className="allergens">Allergens: {allergens}</p>
    <div className="dish-bottom"><div><strong>{money(dish.price)}</strong><span className="eta"><Icon name="clock" size={13}/> Est. {dish.eta_minutes} min</span></div>
    {action&&<button className="outline" onClick={action} disabled={disabled}>{label}</button>}</div></article>;
}
function Message({message,actionable,send,disabled}){
  const result=message.role==="assistant"?catalogueRows(message.text):null;
  return <article className={"message "+message.role}><div className="message-label">{message.role==="assistant"?<><span className="mini-mark"><Icon name="spark" size={15}/></span> Genie</>:"You"}</div>
    {result?<><div className="result-title">Catalogue matches</div><div className="dish-grid">{result.rows.map(d=><DishCard key={d.dish_id} dish={d} label={result.swap?"Replace":"Add"} action={actionable?()=>send((result.swap?"swap to ":"add ")+d.dish_id):null} disabled={disabled}/>)}</div><p className="message-text">{result.tail}</p></>:<div className="message-text">{message.text}</div>}
    {message.role==="assistant"&&<Trace message={message}/>}
  </article>;
}
function Cart({state,send,refresh,disabled}){
  const c=state.cart;
  const blocked=disabled||state.cartStale;
  return <section className="cart-content"><div className="panel-heading"><div><h2>Your cart</h2><span className="muted">{c&&!state.cartStale?c.items.reduce((n,i)=>n+i.quantity,0)+" items":"Waiting for cart"}</span></div><button className="text-button compact" onClick={refresh} disabled={state.busy}>Refresh</button></div>
    {state.cartStale&&<p className="notice" role="status">Cart {c?"may be outdated":"unavailable"}. Refresh to verify the current state.</p>}
    {c&&<><div className="cart-items">{!c.items.length?<div className="empty-cart"><span className="empty-icon"><Icon name="cart" size={30}/></span><h3>{state.cartStale?"Last known cart was empty":"Your cart is empty"}</h3><p>Ask Genie to find something you like.</p></div>:c.items.map(i=><div className="cart-item" key={i.dish_id}><div className="cart-item-title"><div><h3>{i.name}</h3><p>{i.restaurant_name} · {i.dish_id}</p></div><strong>{money(i.line_total)}</strong></div><p className="muted small">{i.veg_type} · {i.jain_friendly?"Jain friendly · ":""}Allergens: {i.allergens.join(", ")||"none listed"} · {i.is_open?"Open":"Closed"}</p><div className="quantity-row"><div className="stepper"><button aria-label={"Decrease "+i.name+" "+i.dish_id} disabled={blocked||i.quantity<=1} onClick={()=>send("set quantity to "+(i.quantity-1)+" "+i.dish_id)}>−</button><span>{i.quantity}</span><button aria-label={"Increase "+i.name+" "+i.dish_id} disabled={blocked||i.quantity>=99} onClick={()=>send("set quantity to "+(i.quantity+1)+" "+i.dish_id)}>+</button></div><button className="text-button danger" disabled={blocked} onClick={()=>send("remove "+i.dish_id)}>Remove</button></div>{i.violations?.map(v=><p className="error small" key={v}>{v}</p>)}</div>)}</div>
    <div className="cart-summary"><div><span>Budget ({c.budget_source==="profile_default"?"profile":"explicit"})</span><strong>{money(c.budget_limit)}</strong></div><div><span>Remaining</span><strong>{money(remaining(c))}</strong></div><div><span>Estimated ETA</span><strong>{c.items.length?c.eta_minutes+" min":"—"}</strong></div><div className="total"><span>Total</span><strong>{money(c.total)}</strong></div></div>
    {c.violations?.length>0&&<div className="notice error" role="alert">{c.violations.map(v=><div key={v}>{v}</div>)}</div>}
    <button className="primary wide" disabled={blocked||!c.items.length||!!c.violations?.length} onClick={()=>send("order this")}>Review order <Icon name="arrow" size={17}/></button>
    <p className="small muted centered">No real payment or delivery.</p></>}
  </section>;
}
function Approval({state,now,send,disabled}){
  if(!state.preview||state.pending==="none")return null;
  const valid=validPreview(state,now),p=state.preview,c=p.cart,second=state.pending==="high_second";
  return <section className="approval" aria-label="Order approval"><div className="panel-heading"><div><h2>{second?"Confirm high-value order":"Review your simulated order"}</h2><p className="muted">{second?"Second approval required for totals above ₹2,000.":"Check the exact cart snapshot before confirming."}</p></div><span className="pill">{second?"Step 2 of 2":"Approval required"}</span></div>
    {c?.items.map(i=><div className="preview-item" key={i.dish_id}><span>{i.name} × {i.quantity}<small>{i.restaurant_name} · {i.veg_type} · Allergens: {i.allergens.join(", ")||"none listed"}</small></span><strong>{money(i.line_total)}</strong></div>)}
    <div className="preview-item"><span>Total / budget</span><strong>{money(c?.total)} / {money(c?.budget_limit)}</strong></div><p className="muted small">Estimated ETA {c?.eta_minutes} min · Expires {new Date(p.expires_at).toLocaleTimeString()} · {valid?Math.ceil((Date.parse(p.expires_at)-now)/1000)+" seconds left":"Preview no longer valid"}</p>
    {!valid&&<p className="notice">Request a fresh preview before approving.</p>}
    <div className="approval-actions"><button className="secondary" disabled={disabled} onClick={()=>send("no")}>Not now</button>{valid?<button className="primary" disabled={disabled} onClick={()=>send("yes")}>{second?"Confirm high-value total":"Confirm simulated order"}</button>:<button className="primary" disabled={disabled||state.cartStale} onClick={()=>send("order this")}>Request fresh preview</button>}</div>
  </section>;
}
function Orders({state,session,disabled}){
  const order=state.orders.find(o=>o.order_id===state.selectedOrder);
  return <section className="orders-panel"><div className="panel-heading"><h2>Your orders</h2><button className="text-button compact" disabled={state.busy} onClick={session.refreshOrders}>Refresh history</button></div>
    {state.ordersLoading&&<p className="small muted" role="status">Loading saved orders…</p>}
    {state.ordersError&&<p className="small" role="alert">{state.ordersError}</p>}
    {!order&&state.ordersLoaded&&!state.ordersError&&!state.ordersLoading&&<div className="empty-cart"><span className="empty-icon"><Icon name="clock" size={30}/></span><h3>No orders yet</h3><p>Your simulated orders will appear here.</p></div>}
    {order&&<><label>Order<select value={order.order_id} onChange={e=>session.selectOrder(e.target.value)}>{state.orders.map(o=><option key={o.order_id} value={o.order_id}>{o.order_id.slice(0,8)} · {o.status} · {money(o.total)}</option>)}</select></label>
    <p className="small muted">Showing up to 50 most recent orders.</p>
    <div className="receipt"><span className="pill">{order.status.replaceAll("_"," ")}</span><h3>Simulated order</h3><p className="order-id">{order.order_id}</p>{order.items.map(i=><div className="preview-item" key={i.dish_id}><span>{i.dish_name} × {i.quantity}<small>{i.restaurant_name} · {money(i.unit_price)} each</small></span></div>)}<div className="preview-item"><strong>Total</strong><strong>{money(order.total)}</strong></div><p className="small muted">Estimated ETA {order.eta_minutes} min · Placed {new Date(order.placed_at).toLocaleString()}{order.cancelled_at?" · Cancelled "+new Date(order.cancelled_at).toLocaleString():""}</p>
    <div className="approval-actions"><button className="secondary" disabled={state.busy} onClick={()=>session.track(order.order_id)}>Refresh status</button><button className="outline danger" disabled={disabled||!["PLACED","ACCEPTED"].includes(order.status)} onClick={()=>session.send("cancel order "+order.order_id)}>Cancel this order</button></div><p className="small muted">Cancellation is subject to the server’s eligibility check.</p></div></>}</section>;
}
function Browse({session,disabled,populate,profile,cartRevision}){
  const [q,setQ]=useState(""),[query,setQuery]=useState(""),[page,setPage]=useState(1),[sort,setSort]=useState("rating"),[menu,setMenu]=useState(null),[data,setData]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState(""),[refreshKey,setRefreshKey]=useState(0);
  useEffect(()=>{
    let live=true;setData(null);setLoading(true);setError("");
    const params=new URLSearchParams({page:String(page),page_size:menu?"8":"5",sort,...(query?{q:query}:{})});
    const path=menu?"/api/restaurants/"+menu+"/menu":"/api/restaurants";
    session.browse(path+"?"+params).then(r=>{if(live)setData(r);}).catch(e=>{if(live)setError(e.message);}).finally(()=>{if(live)setLoading(false);});
    return()=>{live=false;};
  },[session,query,page,sort,menu,profile,cartRevision,refreshKey]);
  return <section className="browse"><h2>{menu?"Restaurant menu":"Discover food"}</h2><p className="muted small">Compatible catalogue results</p>{menu&&<button className="text-button" onClick={()=>{setData(null);setMenu(null);setPage(1);}}>← All restaurants</button>}
    <form className="search-form" onSubmit={e=>{e.preventDefault();setQuery(q.trim());setPage(1);setRefreshKey(k=>k+1);}}><label className="sr-only" htmlFor="browse-search">Search catalogue</label><div className="search-input"><Icon name="search" size={16}/><input id="browse-search" value={q} onChange={e=>setQ(e.target.value)} maxLength={100} placeholder="Search dishes or restaurants"/></div><button className="secondary" type="submit">Search</button></form>
    <label className="small">Sort by<select value={sort} onChange={e=>{setSort(e.target.value);setPage(1);}}><option value="rating">Rating</option><option value="price">Price</option><option value="eta">Estimated ETA</option></select></label>
    {loading&&<p role="status" className="muted">Loading catalogue…</p>}{error&&<p className="error" role="alert">{error}</p>}
    {data&&(menu?Array.isArray(data.dishes):Array.isArray(data.results))&&<><div className="browse-count">{data.total} {menu?"dishes":"restaurants"}{menu?" · "+data.name:""}</div>{data.warnings?.map(w=><p key={w} className="notice small">{w}</p>)}
      {!data.total&&<p className="muted">No compatible results. Try a broader search or another cuisine. Your profile restrictions stay active.</p>}
      {menu?data.dishes.map(d=><DishCard key={d.dish_id} dish={d} label="Ask Genie" disabled={disabled||!data.is_open} action={()=>populate("Show menu for restaurant "+d.restaurant_id)}/>):data.results.map(r=><article className="restaurant-card" key={r.restaurant_id}><div className="restaurant-top"><span className="restaurant-avatar"><Icon name="menu"/></span><span className="rating">★ {r.rating}</span></div><h3>{r.name}</h3><p>{r.cuisine} · {r.city}</p><span className="small">{r.is_open?"Open":"Closed"} · {r.matched_dishes} matches · Est. {r.eta_minutes} min</span><div className="restaurant-bottom"><strong>From {money(r.min_price)}</strong><button className="outline" onClick={()=>{setData(null);setMenu(r.restaurant_id);setQuery("");setQ("");setPage(1);}}>Menu</button></div><button className="text-button" disabled={disabled||!r.is_open} onClick={()=>populate("Show menu for restaurant "+r.restaurant_id)}>Ask Genie →</button></article>)}
      <div className="pager"><button className="secondary" disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Previous</button><span>{page}</span><button className="secondary" disabled={page*data.page_size>=data.total} onClick={()=>setPage(p=>p+1)}>Next</button></div></>}
  </section>;
}
function Workspace({session,onLogout}){
  const state=useSyncExternalStore(session.subscribe,session.getSnapshot),[draft,setDraft]=useState(""),[tab,setTab]=useState("chat"),[profileOpen,setProfileOpen]=useState(false),[now,setNow]=useState(Date.now());
  const chatEnd=useRef(null),composer=useRef(null);
  useEffect(()=>{session.refresh();return()=>session.dispose();},[session]);
  useEffect(()=>{if(!state.preview)return;const t=setInterval(()=>setNow(Date.now()),1000);setNow(Date.now());return()=>clearInterval(t);},[state.preview]);
  useEffect(()=>{if(tab==="chat"&&!profileOpen)chatEnd.current?.scrollIntoView({block:"end"});},[state.messages.length,state.busy,tab,profileOpen]);
  const selected=state.orders.find(o=>o.order_id===state.selectedOrder);
  useEffect(()=>{if(!selected||TERMINAL.has(selected.status)||state.busy)return;const t=setInterval(()=>session.track(selected.order_id),8000);return()=>clearInterval(t);},[session,selected?.order_id,selected?.status,state.busy]);
  const disabled=state.busy||!!state.retry||state.profileUncertain||profileOpen;
  function populate(text){setDraft(text);setTab("chat");setProfileOpen(false);setTimeout(()=>composer.current?.focus(),0);}
  function send(text){setTab("chat");return session.send(text);}
  function submit(e){e.preventDefault();if(disabled||!draft.trim())return;const text=draft;setDraft("");send(text);}
  const count=state.cart?.items.reduce((n,i)=>n+i.quantity,0);
  return <div className="app-shell"><header className="topbar"><Brand/><div className="profile-summary"><Icon name="pin" size={17}/><strong>{state.profile.city}</strong><span className="separator"/><span>{DIETS[state.profile.diet]}</span><span className="separator"/><span>Default budget {money(state.profile.budget)}</span></div><div className="header-actions"><span className="simulation desktop"><span/> Simulated orders only</span><button className="header-button" onClick={()=>{setProfileOpen(true);setTab("chat");}} disabled={state.busy||!!state.retry}><Icon name="user" size={18}/> Profile</button><button className="header-button cart-header" onClick={()=>{setTab("cart");setProfileOpen(false);}}><Icon name="cart" size={18}/> {state.cartStale?"—":count??"—"}</button><button className="text-button" onClick={onLogout}>Log out</button></div></header>
  <div className="mobile-nav" role="navigation" aria-label="Workspace"><button className={tab==="browse"?"active":""} onClick={()=>{setTab("browse");setProfileOpen(false);}}><Icon name="search" size={18}/> Discover</button><button className={tab==="chat"?"active":""} onClick={()=>{setTab("chat");setProfileOpen(false);}}><Icon name="chat" size={18}/> Genie</button><button className={tab==="cart"?"active":""} onClick={()=>{setTab("cart");setProfileOpen(false);}}><Icon name="cart" size={18}/> Cart {state.cartStale?"":count??""}{!state.cartStale&&state.cart?" · "+money(state.cart.total):""}</button></div>
  <main className={"workspace tab-"+tab}><aside className="left-pane"><div className="preferences"><span className="eyebrow">Your preferences</span><p>{DIETS[state.profile.diet]} · {state.profile.city}</p><p className="small">Allergens: {state.profile.allergens.join(", ")||"none specified"}</p><p className="small muted">Backend restrictions stay active.</p></div><Browse session={session} disabled={disabled} populate={populate} profile={state.profile} cartRevision={state.cart?.revision}/></aside>
  <section className="chat-pane" aria-label="Genie chat"><header className="chat-heading"><span className="chat-avatar"><Icon name="spark" size={23}/></span><div><h1>Genie</h1><p>Find food. Plan your cart. Order with approval.</p></div><span className="simulation mobile-only"><span/> Simulated only</span></header>
    {state.error&&<div className="error-banner" role="alert">{state.error}{state.profileUncertain&&<button className="secondary" disabled={state.busy} onClick={session.refresh}>Refresh profile & cart</button>}</div>}
    {state.retry&&<div className="recovery"><h3>Request recovery</h3><p>Retrying uses the original request ID and message. If the result is still uncertain, inspect the cart and known orders before starting a fresh conversation.</p><div className="approval-actions"><button className="secondary" disabled={state.busy} onClick={session.refresh}>Inspect cart &amp; orders</button><button className="primary" disabled={state.busy} onClick={session.retry}>Retry same request</button></div><button className="text-button" disabled={!state.reconciled||state.busy} onClick={()=>{if(window.confirm("A previous operation may have completed. Have you inspected your cart and any known orders? Start a fresh conversation without replaying it?"))session.resumeAfterInspection();}}>Continue after inspection</button></div>}
    {profileOpen?<div className="chat-scroll"><ProfileEditor profile={state.profile} session={session} state={state} onClose={()=>setProfileOpen(false)}/></div>:<>
    <div className="chat-scroll" aria-live="polite">{!state.messages.length&&<div className="welcome"><span className="welcome-mark"><Icon name="spark" size={42}/></span><h2>What are you craving?</h2><p>Tell me what you want, your budget, or how spicy you like it. I’ll find compatible choices from the catalogue.</p><div className="prompt-list">{prompts.map(p=><button key={p} disabled={disabled} onClick={()=>populate(p)}><span>{p}</span><Icon name="arrow" size={17}/></button>)}</div></div>}
    {state.messages.map((m,index)=><Message key={m.id} message={m} actionable={index===state.messages.length-1&&!!state.conversationId&&!state.cartStale} send={send} disabled={disabled}/>)}
    {state.busy&&<div className="loading" role="status"><span className="spinner"/> Genie is working…</div>}
    <Approval state={state} now={now} send={send} disabled={disabled}/>
    <div ref={chatEnd}/></div><form className="composer" onSubmit={submit}><label className="sr-only" htmlFor="message">Message Genie</label><div className="compose-box"><textarea ref={composer} id="message" rows={2} placeholder="Ask Genie about food…" value={draft} maxLength={2000} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();submit(e);}}} disabled={disabled}/><button className="primary send" aria-label="Send message" disabled={disabled||!draft.trim()}><Icon name="send" size={21}/></button></div><div className="composer-footer"><span>Enter to send · Shift+Enter for new line</span><span>{draft.length}/2000</span></div></form></>}
  </section><aside className="right-pane"><Cart state={state} send={send} refresh={session.refresh} disabled={disabled}/><div className="order-divider"/><Orders state={state} session={session} disabled={disabled}/></aside></main></div>;
}
export default function App(){
  const [session,setSession]=useState(null),[notice,setNotice]=useState("");
  const ref=useRef(null);
  function logout(expired=false){ref.current?.dispose();ref.current=null;setSession(null);setNotice(expired?"Your session expired. Please log in again.":"");}
  function login(token,profile){
    ref.current?.dispose();
    const next=createSession({api,token,profile,onExpired:()=>{if(ref.current===next)logout(true);}});
    ref.current=next;setSession(next);setNotice("");
  }
  return session?<Workspace session={session} onLogout={()=>logout()}/>:<Auth onLogin={login} notice={notice}/>;
}
