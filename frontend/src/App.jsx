import { useState } from "react";
import { api } from "./api.js";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const empty = {email:"", password:"", address:"", city:"Hyderabad", diet:"veg", allergens:"", budget:500};

export default function App() {
  const [mode, setMode] = useState("signup");
  const [token, setToken] = useState("");
  const [form, setForm] = useState(empty);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const editProfile = Boolean(token);
  const showProfile = editProfile || mode === "signup";

  function change(event) {
    const {name, value} = event.target;
    setForm(old => ({...old, [name]: value}));
  }
  function profilePayload() {
    return {
      city: form.city, address: form.address, diet: form.diet,
      allergens: form.allergens.split(",").map(a => a.trim()).filter(Boolean),
      budget: Number(form.budget),
    };
  }
  function loadProfile(profile) {
    setForm({...profile, password:"", allergens:profile.allergens.join(", ")});
  }
  async function submit(event) {
    event.preventDefault();
    setBusy(true); setMessage(""); setError(false);
    try {
      if (editProfile) {
        loadProfile(await api("/api/profile", "PUT", profilePayload(), token));
        setMessage("Profile saved.");
      } else {
        const credentials = {email:form.email, password:form.password};
        const body = mode === "signup" ? {...credentials, ...profilePayload()} : credentials;
        const result = await api("/api/auth/" + mode, "POST", body);
        loadProfile(await api("/api/profile", "GET", undefined, result.token));
        setToken(result.token);
        setMessage("Signed in.");
      }
    } catch (err) {
      setError(true); setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }
  function logout() {
    setToken(""); setForm(empty); setMode("login"); setMessage(""); setError(false);
  }
  return (
    <main>
      <header><span className="brand">Twiggy Genie</span>{editProfile && <button className="secondary" onClick={logout}>Log out</button>}</header>
      <section className="panel">
        <h1>{editProfile ? "Your ordering profile" : mode === "signup" ? "Create an account" : "Welcome back"}</h1>
        <form onSubmit={submit}>
          {!editProfile && <>
            <label>Email<input name="email" type="email" value={form.email} onChange={change} required /></label>
            <label>Password<input name="password" type="password" value={form.password} onChange={change} minLength={mode==="signup"?10:1} maxLength={128} required /></label>
          </>}
          {showProfile && <>
            <label>City<select name="city" value={form.city} onChange={change}>{cities.map(city => <option key={city}>{city}</option>)}</select></label>
            <label>Delivery address<input name="address" value={form.address} onChange={change} required maxLength={500} /></label>
            <label>Diet<select name="diet" value={form.diet} onChange={change}>
              <option value="veg">Vegetarian</option><option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option>
            </select></label>
            <label>Allergens (comma separated)<input name="allergens" value={form.allergens} onChange={change} placeholder="peanut, dairy" /></label>
            <label>Default budget (₹)<input name="budget" type="number" min="1" step="1" value={form.budget} onChange={change} required /></label>
          </>}
          <button disabled={busy}>{busy?"Please wait…":editProfile?"Save profile":mode==="signup"?"Create account":"Log in"}</button>
        </form>
        {!editProfile && <button className="secondary" disabled={busy} onClick={()=>{setMode(mode==="signup"?"login":"signup");setMessage("");setError(false);}}>{mode==="signup"?"Already registered? Log in":"New here? Create an account"}</button>}
        {message && <p role={error?"alert":"status"} className={error?"error":"success"}>{message}</p>}
      </section>
    </main>
  );
}
