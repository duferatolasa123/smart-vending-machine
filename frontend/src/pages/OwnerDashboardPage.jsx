import { useEffect, useState } from "react";
import { LogOut, RefreshCw, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

const OWNER_TOKEN_KEY = "smartvend-owner-token";

export default function OwnerDashboardPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(OWNER_TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [machines, setMachines] = useState([]);
  const [selectedMachine, setSelectedMachine] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [catalogPrices, setCatalogPrices] = useState({});
  const [slots, setSlots] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [orders, setOrders] = useState([]);
  const [adjustment, setAdjustment] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadMachines(activeToken = token) {
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/owner/machines", { token: activeToken });
      setMachines(result);
      setSelectedMachine(current => result.find(machine => machine.id === current?.id) || result[0] || null);
    } catch (requestError) {
      setError(requestError.message || "Could not load owned machines.");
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
      sessionStorage.setItem(OWNER_TOKEN_KEY, result.access_token);
      setToken(result.access_token);
      await loadMachines(result.access_token);
    } catch (requestError) {
      setError(requestError.message || "Login failed.");
      setBusy(false);
    }
  }

  useEffect(() => {
    if (token) loadMachines(token);
  }, []);

  useEffect(() => {
    if (!selectedMachine || !token) {
      setCatalog([]);
      return;
    }
    Promise.all([
      apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog`, { token }),
      apiRequest(`/api/owner/machines/${selectedMachine.id}/slots`, { token }),
      apiRequest(`/api/owner/machines/${selectedMachine.id}/inventory`, { token }),
      apiRequest(`/api/owner/machines/${selectedMachine.id}/orders`, { token }),
    ]).then(([nextCatalog, nextSlots, nextInventory, nextOrders]) => {
      setCatalog(nextCatalog);
      setCatalogPrices(Object.fromEntries(nextCatalog.map(item => [item.product_id, item.price])));
      setSlots(nextSlots);
      setInventory(nextInventory);
      setOrders(nextOrders);
    }).catch(requestError => setError(requestError.message || "Could not load machine data."));
  }, [selectedMachine, token]);

  async function adjustInventory(record) {
    const quantityChanged = Number(adjustment[record.id] || 0);
    if (!quantityChanged) return;
    try {
      const updated = await apiRequest(`/api/owner/machines/${selectedMachine.id}/inventory/${record.id}/adjustments`, {
        method: "POST",
        token,
        body: JSON.stringify({ quantity_changed: quantityChanged, movement_type: "OWNER_ADJUSTMENT" }),
      });
      setInventory(current => current.map(item => item.id === updated.id ? updated : item));
      setAdjustment(current => ({ ...current, [record.id]: "" }));
    } catch (requestError) {
      setError(requestError.message || "Could not adjust inventory.");
    }
  }

  async function updateCatalog(item) {
    try {
      const updated = await apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog/${item.product_id}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ price: Number(catalogPrices[item.product_id]), is_active: item.is_active }),
      });
      setCatalog(current => current.map(product => product.product_id === updated.product_id ? updated : product));
      setCatalogPrices(current => ({ ...current, [item.product_id]: updated.price }));
    } catch (requestError) {
      setError(requestError.message || "Could not update catalog.");
    }
  }

  function logout() {
    sessionStorage.removeItem(OWNER_TOKEN_KEY);
    setToken("");
    setMachines([]);
    setSelectedMachine(null);
    setCatalog([]);
    setSlots([]);
    setInventory([]);
    setOrders([]);
  }

  if (!token) return <section className="page admin-page">
    <div className="admin-heading"><div><span className="eyebrow">OWNER ACCESS</span><h1>Manage your <em>machines.</em></h1><p>Sign in to view machines assigned to your account.</p></div><ShieldCheck size={32}/></div>
    <form className="customer-details" onSubmit={login}>
      <label>Email<input type="email" value={email} onChange={event => setEmail(event.target.value)} required /></label>
      <label>Password<input type="password" value={password} onChange={event => setPassword(event.target.value)} required /></label>
      {error && <p className="payment-error" role="alert">{error}</p>}
      <button className="primary-touch-button" type="submit" disabled={busy}>{busy ? "SIGNING IN..." : "SIGN IN"}</button>
    </form>
  </section>;

  return <section className="page admin-page">
    <div className="admin-heading"><div><span className="eyebrow">OWNER DASHBOARD</span><h1>Your <em>machines.</em></h1><p>Manage only machines assigned to your account.</p></div><button className="header-home" onClick={logout} aria-label="Sign out"><LogOut size={19}/></button></div>
    {error && <p className="payment-error" role="alert">{error}</p>}
    <div className="admin-grid">
      {machines.map(machine => <button className="admin-stat" key={machine.id} onClick={() => setSelectedMachine(machine)}><small>{machine.machine_code}</small><strong>{machine.name}</strong><span>{machine.status} · {machine.lifecycle_status}</span></button>)}
    </div>
    {!machines.length && !busy && <div className="admin-notice"><h2>No assigned machines</h2><p>Your account does not have an active machine ownership record yet.</p></div>}
    {selectedMachine && <div className="admin-notice"><div className="admin-heading"><div><h2>{selectedMachine.name}</h2><p>{selectedMachine.location_description || "No location recorded."}</p></div><button className="header-home" onClick={() => loadMachines()} aria-label="Refresh"><RefreshCw size={18}/></button></div>
      <h3>Catalog and prices</h3>{catalog.length ? <ul>{catalog.map(item => <li key={item.product_id}>{item.name} — <input aria-label={`Price for ${item.name}`} type="number" min="0" step="0.01" value={catalogPrices[item.product_id] ?? item.price} onChange={event => setCatalogPrices(current => ({ ...current, [item.product_id]: event.target.value }))}/> ETB <button className="primary-button" onClick={() => updateCatalog(item)}>Save</button>{item.is_active ? "" : " (inactive)"}</li>)}</ul> : <p>No catalog products configured.</p>}
      <h3>Inventory</h3>{inventory.length ? <ul>{inventory.map(record => { const slot = slots.find(item => item.id === record.machine_slot_id); return <li key={record.id}>{slot?.slot_code || "Slot"}: {record.quantity} available ({record.reserved_quantity} reserved) <input aria-label={`Adjust ${slot?.slot_code || "inventory"}`} type="number" value={adjustment[record.id] || ""} onChange={event => setAdjustment(current => ({ ...current, [record.id]: event.target.value }))}/><button className="primary-button" onClick={() => adjustInventory(record)}>Adjust</button></li>; })}</ul> : <p>No inventory records configured.</p>}
      <h3>Recent orders</h3>{orders.length ? <ul>{orders.slice(0, 10).map(order => <li key={order.id}>{order.order_number} — {order.status} — ETB {Number(order.total_amount).toFixed(2)}</li>)}</ul> : <p>No orders for this machine.</p>}
    </div>}
  </section>;
}
