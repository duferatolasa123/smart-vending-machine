import { useEffect, useState } from "react";
import { LogOut, RefreshCw, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

const TOKEN_KEY = "smartvend-machine-admin-token";

export default function MachineAdminDashboardPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [machines, setMachines] = useState([]);
  const [selected, setSelected] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadMachines(activeToken = token) {
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/machine-admin/machines", { token: activeToken });
      setMachines(result);
      setSelected(current => result.find(machine => machine.id === current?.id) || result[0] || null);
    } catch (requestError) {
      setError(requestError.message || "Could not load assigned machines.");
    } finally {
      setBusy(false);
    }
  }

  async function login(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/admin/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      sessionStorage.setItem(TOKEN_KEY, result.access_token);
      setToken(result.access_token);
      await loadMachines(result.access_token);
    } catch (requestError) {
      setError(requestError.message || "Login failed.");
      setBusy(false);
    }
  }

  useEffect(() => { if (token) loadMachines(token); }, []);

  useEffect(() => {
    if (!selected || !token || !selected.permissions.includes("catalog:read")) {
      setCatalog([]);
      return;
    }
    apiRequest(`/api/owner/machines/${selected.id}/catalog`, { token })
      .then(setCatalog)
      .catch(requestError => setError(requestError.message || "Could not load catalog."));
  }, [selected, token]);

  function logout() {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setMachines([]);
    setSelected(null);
  }

  if (!token) return <section className="page admin-page"><div className="admin-heading"><div><span className="eyebrow">MACHINE ADMIN ACCESS</span><h1>Assigned <em>machines.</em></h1><p>Sign in to manage only machines delegated to you.</p></div><ShieldCheck size={32}/></div><form className="customer-details" onSubmit={login}><label>Email<input type="email" value={email} onChange={event => setEmail(event.target.value)} required /></label><label>Password<input type="password" value={password} onChange={event => setPassword(event.target.value)} required /></label>{error && <p className="payment-error" role="alert">{error}</p>}<button className="primary-touch-button" type="submit" disabled={busy}>{busy ? "SIGNING IN..." : "SIGN IN"}</button></form></section>;

  return <section className="page admin-page"><div className="admin-heading"><div><span className="eyebrow">MACHINE ADMIN</span><h1>Delegated <em>access.</em></h1><p>You can access only assigned machines and granted permissions.</p></div><div><button className="header-home" onClick={() => loadMachines()} aria-label="Refresh"><RefreshCw size={18}/></button><button className="header-home" onClick={logout} aria-label="Sign out"><LogOut size={18}/></button></div></div>{error && <p className="payment-error" role="alert">{error}</p>}<div className="admin-grid">{machines.map(machine => <button className="admin-stat" key={machine.id} onClick={() => setSelected(machine)}><small>{machine.machine_code}</small><strong>{machine.name}</strong><span>{machine.status} · {machine.lifecycle_status}</span><small>{machine.permissions.join(", ")}</small></button>)}</div>{!machines.length && !busy && <div className="admin-notice"><h2>No active assignments</h2><p>Your account has no active machine assignments.</p></div>}{selected && <div className="admin-notice"><h2>{selected.name}</h2><p>Permissions: {selected.permissions.join(", ")}</p>{selected.permissions.includes("catalog:read") ? <><h3>Catalog</h3>{catalog.length ? <ul>{catalog.map(item => <li key={item.product_id}>{item.name} — ETB {Number(item.price).toFixed(2)}</li>)}</ul> : <p>No catalog configured.</p>}</> : <p>Catalog access has not been granted.</p>}</div>}</section>;
}
