import { useEffect, useState } from "react";
import { Activity, LogOut, RefreshCw, ShieldCheck, Tag } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";

const COMPANY_TOKEN_KEY = "smartvend-company-token";

export default function CompanyDashboardPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(COMPANY_TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [machines, setMachines] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadStatus(activeToken = token) {
    setBusy(true);
    setError("");
    try {
      setMachines(await apiRequest("/api/company/machines", { token: activeToken }));
    } catch (requestError) {
      setError(requestError.message || "Could not load company machine status.");
    } finally {
      setBusy(false);
    }
  }

  async function login(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/admin/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      sessionStorage.setItem(COMPANY_TOKEN_KEY, result.access_token);
      setToken(result.access_token);
      await loadStatus(result.access_token);
    } catch (requestError) {
      setError(requestError.message || "Login failed.");
      setBusy(false);
    }
  }

  useEffect(() => {
    if (token) loadStatus(token);
  }, []);

  function logout() {
    sessionStorage.removeItem(COMPANY_TOKEN_KEY);
    setToken("");
    setMachines([]);
  }

  if (!token) return <section className="page admin-page">
    <div className="admin-heading"><div><span className="eyebrow">COMPANY ACCESS</span><h1>Monitor your <em>fleet.</em></h1><p>Sign in to view technical machine status.</p></div><ShieldCheck size={32}/></div>
    <form className="customer-details" onSubmit={login}>
      <label>Email<input type="email" value={email} onChange={event => setEmail(event.target.value)} required /></label>
      <label>Password<input type="password" value={password} onChange={event => setPassword(event.target.value)} required /></label>
      {error && <p className="payment-error" role="alert">{error}</p>}
      <button className="primary-touch-button" type="submit" disabled={busy}>{busy ? "SIGNING IN..." : "SIGN IN"}</button>
    </form>
  </section>;

  return <section className="page admin-page">
    <div className="admin-heading"><div><span className="eyebrow">COMPANY STATUS</span><h1>Machine <em>health.</em></h1><p>Technical visibility only. Sold machines remain owner-controlled.</p></div><div className="company-actions"><Link className="secondary-touch-button" to="/company/machine-sales"><Tag size={16}/> MACHINE SALES</Link><button className="header-home" onClick={() => loadStatus()} aria-label="Refresh"><RefreshCw size={18}/></button><button className="header-home" onClick={logout} aria-label="Sign out"><LogOut size={18}/></button></div></div>
    {error && <p className="payment-error" role="alert">{error}</p>}
    <div className="admin-grid">
      {machines.map(machine => <article className="admin-stat" key={machine.id}><span className="stat-icon"><Activity size={20}/></span><small>{machine.machine_code}</small><strong>{machine.name}</strong><span>{machine.status} · {machine.lifecycle_status}</span><small>Firmware: {machine.firmware_version || "Unknown"}</small><small>Last seen: {machine.last_seen_at ? new Date(machine.last_seen_at).toLocaleString() : "Never"}</small></article>)}
    </div>
    {!machines.length && !busy && <div className="admin-notice"><h2>No active machines</h2><p>No active company machines are currently available for technical status viewing.</p></div>}
  </section>;
}
