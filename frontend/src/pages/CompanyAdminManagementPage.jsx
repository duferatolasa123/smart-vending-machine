import { useEffect, useState } from "react";
import { KeyRound, UserPlus, Users } from "lucide-react";
import { apiRequest } from "../services/api";
import PortalSignIn from "../components/PortalSignIn";
import { CompanyNavigation } from "../components/PortalNavigation";

const TOKEN_KEY = "smartvend-company-token";

export default function CompanyAdminManagementPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [admins, setAdmins] = useState([]);
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadData(activeToken = token) {
    setBusy(true); setError("");
    try { setAdmins(await apiRequest("/api/company/admins", { token: activeToken })); }
    catch (requestError) { setError(requestError.message || "Could not load company access settings."); }
    finally { setBusy(false); }
  }

  async function login(event) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const result = await apiRequest("/api/admin/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      sessionStorage.setItem(TOKEN_KEY, result.access_token); setToken(result.access_token); await loadData(result.access_token);
    } catch (requestError) { setError(requestError.message || "Login failed."); setBusy(false); }
  }

  useEffect(() => { if (token) loadData(token); }, []);

  async function createAdmin(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      await apiRequest("/api/company/admins", { method: "POST", token, body: JSON.stringify(form) });
      setForm({ full_name: "", email: "", password: "" }); setNotice("Owner workspace administrator created successfully."); await loadData(token);
    } catch (requestError) { setError(requestError.message || "Could not create the owner workspace administrator."); setBusy(false); }
  }

  if (!token) return <PortalSignIn tone="company" eyebrow="COMPANY ACCESS" title="Manage your" highlight="team." description="Sign in as the company administrator to manage the company workspace and create the owner workspace administrator." email={email} setEmail={setEmail} password={password} setPassword={setPassword} error={error} busy={busy} onSubmit={login} features={["One company administrator with full control", "One owner workspace administrator", "Clear role-based access"]} />;

  return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading"><div><span className="portal-eyebrow">TEAM ACCESS</span><h1>Manage the two <em>admins.</em></h1><p>Your company workspace has one full-control administrator and one owner-workspace administrator.</p></div></header>
    <CompanyNavigation />
    {error && <p className="portal-alert" role="alert">{error}</p>}
    {notice && <p className="portal-success" role="status">{notice}</p>}
    <div className="portal-admin-layout">
      <section className="portal-data-panel"><header><div><span className="portal-eyebrow">OWNER WORKSPACE ADMIN</span><h2>Create access</h2><p>This administrator controls owner workspace operations.</p></div><UserPlus size={19}/></header>
        <form className="portal-admin-form" onSubmit={createAdmin}>
          <label>Full name<input value={form.full_name} onChange={event => setForm({ ...form, full_name: event.target.value })} minLength="2" maxLength="150" required /></label>
          <label>Email address<input type="email" value={form.email} onChange={event => setForm({ ...form, email: event.target.value })} required /></label>
          <label>Temporary password<input type="password" value={form.password} onChange={event => setForm({ ...form, password: event.target.value })} minLength="12" maxLength="128" required /><small>Use at least 12 characters.</small></label>
          <button className="portal-login-submit" type="submit" disabled={busy}><span>{busy ? "CREATING..." : "CREATE OWNER ADMIN"}</span><KeyRound size={17}/></button>
        </form>
      </section>
      <section className="portal-data-panel"><header><div><span className="portal-eyebrow">CURRENT TEAM</span><h2>Workspace administrators</h2><p>Exactly one owner workspace administrator may be created.</p></div><Users size={19}/></header>
        {admins.length ? <div className="portal-record-list">{admins.map(admin => <article className="portal-record-row" key={admin.id}><div className="portal-record-main"><strong>{admin.full_name}</strong><span>{admin.email}</span></div><div className="portal-admin-assignment"><b>Owner workspace</b><small>Active</small></div></article>)}</div> : <div className="portal-empty-state"><span><Users size={22}/></span><h2>No owner admin yet</h2><p>Create the owner workspace administrator from this page.</p></div>}
      </section>
    </div>
  </section>;
}
