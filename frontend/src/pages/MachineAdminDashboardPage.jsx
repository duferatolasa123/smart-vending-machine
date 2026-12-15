import { useEffect, useState } from "react";
import { Activity, ArrowUpRight, Box, LogOut, Package, RefreshCw, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";
import PortalSignIn from "../components/PortalSignIn";
import { MACHINE_ADMIN_NAV_ITEMS, SectionNavigation } from "../components/PortalNavigation";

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

  if (!token) return <PortalSignIn
    tone="machine-admin"
    eyebrow="MACHINE ADMIN ACCESS"
    title="Focused access for"
    highlight="your shift."
    description="Open the machines delegated to you and work within the permissions granted by the owner."
    email={email}
    setEmail={setEmail}
    password={password}
    setPassword={setPassword}
    error={error}
    busy={busy}
    onSubmit={login}
    features={["Only assigned machines are visible", "Access follows your granted permissions", "Machine owners retain control"]}
  />;

  return <section className="page portal-page portal-dashboard portal-tone-machine-admin">
    <header className="portal-page-heading">
      <div><span className="portal-eyebrow">MACHINE ADMIN WORKSPACE</span><h1>Delegated <em>access.</em></h1><p>Work only with the machines and capabilities assigned to your account.</p></div>
      <div className="portal-heading-actions"><button className="portal-icon-action" onClick={() => loadMachines()} aria-label="Refresh assigned machines" disabled={busy}><RefreshCw size={17}/></button><button className="portal-icon-action" onClick={logout} aria-label="Sign out"><LogOut size={17}/></button></div>
    </header>
    <SectionNavigation label="MACHINE ADMIN WORKSPACE" items={selected ? MACHINE_ADMIN_NAV_ITEMS : MACHINE_ADMIN_NAV_ITEMS.slice(0, 1)} />
    {error && <p className="portal-alert" role="alert">{error}</p>}
    <div className="portal-section-heading" id="admin-assignments"><div><span className="portal-eyebrow">ASSIGNMENTS</span><h2>Machines you can access</h2></div><span className="portal-section-count">{busy ? "Loading…" : `${machines.length} assigned`}</span></div>
    {machines.length ? <div className="portal-machine-grid portal-owner-machine-grid">
      {machines.map(machine => <button className={`portal-machine-card portal-machine-select ${selected?.id === machine.id ? "is-selected" : ""}`} key={machine.id} onClick={() => setSelected(machine)}>
        <div className="portal-machine-card-top"><span className="portal-machine-symbol"><Activity size={19}/></span><span className={`portal-status-pill ${machine.status === "online" ? "is-online" : "is-offline"}`}><i/>{machine.status || "unknown"}</span></div>
        <span className="portal-machine-code">{machine.machine_code}</span><h3>{machine.name}</h3>
        <p className="portal-machine-lifecycle">{String(machine.lifecycle_status || "status unavailable").replaceAll("_", " ")}</p>
        <div className="portal-permission-chips">{machine.permissions.map(permission => <span key={permission}>{permission.replaceAll(":", " · ")}</span>)}</div>
      </button>)}
    </div> : !busy && <div className="portal-empty-state"><span><Activity size={22}/></span><h2>No active assignments</h2><p>Your account has no active machine assignments.</p></div>}
    {selected && <section className="portal-workspace-panel" id="admin-permissions">
      <header className="portal-workspace-heading"><div><span className="portal-eyebrow">ASSIGNED MACHINE</span><h2>{selected.name}</h2><p>{selected.machine_code} · {String(selected.lifecycle_status || "status unavailable").replaceAll("_", " ")}</p></div><span className={`portal-status-pill ${selected.status === "online" ? "is-online" : "is-offline"}`}><i/>{selected.status || "unknown"}</span></header>
      <div className="portal-detail-banner"><span className="portal-metric-icon"><Box size={19}/></span><div><strong>Permission scope</strong><p>Your available tools are based on this assignment and can be changed by the machine owner.</p></div></div>
      <div className="portal-section-heading portal-inner-section-heading"><div><span className="portal-eyebrow">CURRENT ACCESS</span><h2>Granted permissions</h2></div></div>
      <div className="portal-permission-list">{selected.permissions.map(permission => <span key={permission} className="portal-permission-item"><ShieldCheck size={15}/>{permission.replaceAll(":", " · ")}</span>)}</div>
      <section className="portal-data-panel portal-machine-admin-catalog" id="admin-catalog"><header><div><h3>Product catalog</h3><p>Read-only product and pricing information for this machine.</p></div><Package size={17}/></header>
        {!selected.permissions.includes("catalog:read") ? <p className="portal-panel-empty">Catalog access has not been granted for this assignment.</p> : catalog.length ? <div className="portal-record-list">{catalog.map(item => <article className="portal-record-row" key={item.product_id}><div className="portal-record-main"><strong>{item.name}</strong><span>{item.is_active ? "Available in catalog" : "Inactive"}</span></div><b className="portal-catalog-price">ETB {Number(item.price).toFixed(2)} <ArrowUpRight size={14}/></b></article>)}</div> : <p className="portal-panel-empty">No catalog products are configured.</p>}
      </section>
    </section>}
  </section>;
}
