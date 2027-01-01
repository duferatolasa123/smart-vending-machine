import { useEffect, useState } from "react";
import { Activity, Building2, Clock3, LogOut, RefreshCw } from "lucide-react";
import { apiRequest } from "../services/api";
import PortalSignIn from "../components/PortalSignIn";
import { CompanyNavigation } from "../components/PortalNavigation";

const COMPANY_TOKEN_KEY = "smartvend-company-token";

export default function CompanyDashboardPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(COMPANY_TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [isRegistering, setIsRegistering] = useState(false);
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

  async function register(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/admin/auth/register-company", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      sessionStorage.setItem(COMPANY_TOKEN_KEY, result.access_token);
      setToken(result.access_token);
      await loadStatus(result.access_token);
    } catch (requestError) {
      setError(requestError.message || "Could not create the company account.");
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

  if (!token) return <PortalSignIn
    tone="company"
    eyebrow="COMPANY ACCESS"
    title="A clearer view of your"
    highlight="fleet."
    description="Use the company workspace to review the technical status reported by machines across your active fleet. Check which units are online, identify machines that are offline or have stopped reporting, and open the appropriate management area when a machine needs follow-up. Owner-controlled machines keep their separate owner permissions."
    email={email}
    setEmail={setEmail}
    password={password}
    setPassword={setPassword}
    error={error}
    busy={busy}
    onSubmit={isRegistering ? register : login}
    features={["Review reported status and last-seen information", "Keep company visibility separate from owner controls", "Use account permissions for each operations area"]}
    showCreateAccount
    isRegistering={isRegistering}
    onToggleMode={() => { setIsRegistering(current => !current); setError(""); }}
    fullName={fullName}
    setFullName={setFullName}
    minimal
  />;

  const onlineCount = machines.filter(machine => machine.status === "online").length;
  const attentionCount = machines.length - onlineCount;

  return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading">
      <div><span className="portal-eyebrow">COMPANY OPERATIONS</span><h1>Machine <em>health.</em></h1><p>Review the current status, firmware information, and last reported activity for machines in the company fleet. This view helps your team notice units that may need follow-up while keeping sold machines and their owner controls within the appropriate owner workspace.</p></div>
      <div className="portal-heading-actions">
        <button className="portal-icon-action" onClick={() => loadStatus()} aria-label="Refresh machine status" disabled={busy}><RefreshCw size={17}/></button>
        <button className="portal-icon-action" onClick={logout} aria-label="Sign out"><LogOut size={17}/></button>
      </div>
    </header>
    <CompanyNavigation />
    {error && <p className="portal-alert" role="alert">{error}</p>}
    <div className="portal-metric-grid">
      <article className="portal-metric-card"><span className="portal-metric-icon"><Building2 size={19}/></span><small>ACTIVE FLEET</small><strong>{machines.length}</strong><span>machines in your company view</span></article>
      <article className="portal-metric-card"><span className="portal-metric-icon portal-metric-success"><Activity size={19}/></span><small>ONLINE</small><strong>{onlineCount}</strong><span>reporting an online status</span></article>
      <article className="portal-metric-card"><span className="portal-metric-icon portal-metric-warm"><Clock3 size={19}/></span><small>NEEDS ATTENTION</small><strong>{attentionCount}</strong><span>offline or not currently reporting</span></article>
    </div>
    <div className="portal-section-heading"><div><span className="portal-eyebrow">FLEET OVERVIEW</span><h2>Your machines</h2></div><span className="portal-section-count">{busy ? "Refreshing…" : `${machines.length} total`}</span></div>
    {machines.length ? <div className="portal-machine-grid">
      {machines.map(machine => <article className="portal-machine-card" key={machine.id}>
        <div className="portal-machine-card-top"><span className="portal-machine-symbol"><Activity size={19}/></span><span className={`portal-status-pill ${machine.status === "online" ? "is-online" : "is-offline"}`}><i/>{machine.status || "unknown"}</span></div>
        <span className="portal-machine-code">{machine.machine_code}</span>
        <h3>{machine.name}</h3>
        <p className="portal-machine-lifecycle">{String(machine.lifecycle_status || "status unavailable").replaceAll("_", " ")}</p>
        <div className="portal-machine-meta"><span>Firmware</span><b>{machine.firmware_version || "Unknown"}</b></div>
        <div className="portal-machine-meta"><span>Last seen</span><b>{machine.last_seen_at ? new Date(machine.last_seen_at).toLocaleString() : "Never"}</b></div>
      </article>)}
    </div> : !busy && <div className="portal-empty-state"><span><Building2 size={22}/></span><h2>No active machines</h2><p>There are no active company machines available in this view yet. When machines are registered and reporting, their status and technical details will appear here for review.</p></div>}
  </section>;
}
