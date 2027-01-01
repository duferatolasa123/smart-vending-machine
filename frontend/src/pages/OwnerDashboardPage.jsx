import { useEffect, useState } from "react";
import { Activity, Box, Clock3, LogOut, Package, Pause, Play, Plus, RefreshCw, Save, ShieldAlert, Trash2, Upload } from "lucide-react";
import { apiRequest } from "../services/api";
import PortalSignIn from "../components/PortalSignIn";
import { OWNER_NAV_ITEMS, SectionNavigation } from "../components/PortalNavigation";

const OWNER_TOKEN_KEY = "smartvend-owner-token";

export default function OwnerDashboardPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(OWNER_TOKEN_KEY) || "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [machines, setMachines] = useState([]);
  const [selectedMachine, setSelectedMachine] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [catalogPrices, setCatalogPrices] = useState({});
  const [catalogDrafts, setCatalogDrafts] = useState({});
  const [categories, setCategories] = useState([]);
  const [productForm, setProductForm] = useState({ slot_id: "", category_id: "", name: "", sku: "", description: "", price: "", image_data: "" });
  const [slots, setSlots] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [orders, setOrders] = useState([]);
  const [timeline, setTimeline] = useState([]);
  const [controlBusy, setControlBusy] = useState(false);
  const [rackBusy, setRackBusy] = useState("");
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
      apiRequest(`/api/owner/machines/${selectedMachine.id}/timeline`, { token }),
      apiRequest("/api/categories/"),
    ]).then(([nextCatalog, nextSlots, nextInventory, nextOrders, nextTimeline, nextCategories]) => {
      setCatalog(nextCatalog);
      setCatalogDrafts(Object.fromEntries(nextCatalog.map(item => [item.product_id, { name: item.name, sku: item.sku, description: item.description || "", price: item.price, category_id: item.category_id, image_data: item.image_data || "", is_active: item.is_active }])));
      setCatalogPrices(Object.fromEntries(nextCatalog.map(item => [item.product_id, item.price])));
      setSlots(nextSlots);
      setInventory(nextInventory);
      setOrders(nextOrders);
      setTimeline(nextTimeline);
      setCategories(nextCategories);
    }).catch(requestError => setError(requestError.message || "Could not load machine data."));
  }, [selectedMachine, token]);

  async function setOperationalStatus(operational_status) {
    if (!selectedMachine || controlBusy) return;
    const label = operational_status === "OUT_OF_SERVICE" ? "mark this machine out of service" : operational_status === "PAUSED" ? "pause sales" : "resume sales";
    if (!window.confirm(`Are you sure you want to ${label}?`)) return;
    setControlBusy(true);
    setError("");
    try {
      const updated = await apiRequest(`/api/owner/machines/${selectedMachine.id}/operational-status`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ operational_status }),
      });
      setSelectedMachine(updated);
      setMachines(current => current.map(machine => machine.id === updated.id ? updated : machine));
      const nextTimeline = await apiRequest(`/api/owner/machines/${updated.id}/timeline`, { token });
      setTimeline(nextTimeline);
    } catch (requestError) {
      setError(requestError.message || "Could not update machine status.");
    } finally {
      setControlBusy(false);
    }
  }

  async function adjustRackCell(record, cell) {
    const key = `${record.id}:${cell.row_number}:${cell.column_number}`;
    if (rackBusy) return;
    setRackBusy(key);
    try {
      const updated = await apiRequest(`/api/owner/machines/${selectedMachine.id}/inventory/${record.id}/cells/${cell.row_number}/${cell.column_number}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ is_occupied: !cell.is_occupied, movement_type: "OWNER_RACK_ADJUSTMENT" }),
      });
      setInventory(current => current.map(item => item.id === updated.id ? updated : item));
    } catch (requestError) {
      setError(requestError.message || "Could not adjust inventory.");
    } finally {
      setRackBusy("");
    }
  }

  async function updateCatalog(item) {
    const draft = catalogDrafts[item.product_id] || {};
    try {
      const updated = await apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog/${item.product_id}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ ...draft, price: Number(catalogPrices[item.product_id] ?? draft.price), is_active: draft.is_active }),
      });
      setCatalog(current => current.map(product => product.product_id === updated.product_id ? updated : product));
      setCatalogPrices(current => ({ ...current, [item.product_id]: updated.price }));
    } catch (requestError) {
      setError(requestError.message || "Could not update catalog.");
    }
  }

  async function addCatalogProduct(event) {
    event.preventDefault();
    setError("");
    try {
      await apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog`, { method: "POST", token, body: JSON.stringify({ ...productForm, price: Number(productForm.price) }) });
      setProductForm({ slot_id: "", category_id: "", name: "", sku: "", description: "", price: "", image_data: "" });
      const nextCatalog = await apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog`, { token });
      setCatalog(nextCatalog);
      setCatalogDrafts(Object.fromEntries(nextCatalog.map(item => [item.product_id, { name: item.name, sku: item.sku, description: item.description || "", price: item.price, category_id: item.category_id, image_data: item.image_data || "", is_active: item.is_active }])));
    } catch (requestError) { setError(requestError.message || "Could not add product."); }
  }

  async function deleteCatalogProduct(item) {
    if (!window.confirm(`Remove ${item.name} from this machine?`)) return;
    try {
      await apiRequest(`/api/owner/machines/${selectedMachine.id}/catalog/${item.product_id}`, { method: "DELETE", token });
      setCatalog(current => current.filter(product => product.product_id !== item.product_id));
    } catch (requestError) { setError(requestError.message || "Could not remove product."); }
  }

  function readProductImage(event, target) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (file.size > 1_500_000) { setError("Images must be smaller than 1.5 MB."); return; }
    const reader = new FileReader();
    reader.onload = () => target === "new" ? setProductForm(current => ({ ...current, image_data: reader.result })) : setCatalogDrafts(current => ({ ...current, [target]: { ...current[target], image_data: reader.result } }));
    reader.readAsDataURL(file);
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
    setTimeline([]);
  }

  if (!token) return <PortalSignIn
    tone="owner"
    eyebrow="MACHINE OWNER ACCESS"
    title="Your machines,"
    highlight="your way."
    description="Sign in to open the machines assigned to you and review the workspace available for each one. Depending on the account and machine setup, you can update product details and prices, manage rack stock, review order activity, and pause or resume sales."
    email={email}
    setEmail={setEmail}
    password={password}
    setPassword={setPassword}
    error={error}
    busy={busy}
    onSubmit={login}
    features={["Open only the machines connected to your owner account", "Manage configured product listings, prices, and rack stock", "Review recent orders, machine activity, and control changes"]}
    minimal
  />;

  return <section className="page portal-page portal-dashboard portal-tone-owner">
    <header className="portal-page-heading">
      <div><span className="portal-eyebrow">OWNER WORKSPACE</span><h1>Your <em>machines.</em></h1><p>Select an assigned machine to manage its operating details from one workspace. Depending on the configuration, you can update product information and prices, load or remove rack stock, review orders and machine events, and control whether new sales are enabled.</p></div>
      <button className="portal-icon-action" onClick={logout} aria-label="Sign out"><LogOut size={17}/></button>
    </header>
    <SectionNavigation label="OWNER WORKSPACE" items={selectedMachine ? OWNER_NAV_ITEMS : OWNER_NAV_ITEMS.slice(0, 1)} />
    {error && <p className="portal-alert" role="alert">{error}</p>}
    <div className="portal-section-heading" id="owner-machines"><div><span className="portal-eyebrow">YOUR FLEET</span><h2>Assigned machines</h2></div><span className="portal-section-count">{busy ? "Loading…" : `${machines.length} assigned`}</span></div>
    {machines.length ? <div className="portal-machine-grid portal-owner-machine-grid">
      {machines.map(machine => <button className={`portal-machine-card portal-machine-select ${selectedMachine?.id === machine.id ? "is-selected" : ""}`} key={machine.id} onClick={() => setSelectedMachine(machine)}>
        <div className="portal-machine-card-top"><span className="portal-machine-symbol"><Package size={19}/></span><span className={`portal-status-pill ${machine.status === "online" ? "is-online" : "is-offline"}`}><i/>{machine.status || "unknown"}</span></div>
        <span className="portal-machine-code">{machine.machine_code}</span><h3>{machine.name}</h3>
        <p className="portal-machine-lifecycle">{String(machine.lifecycle_status || "status unavailable").replaceAll("_", " ")}</p>
      </button>)}
    </div> : !busy && <div className="portal-empty-state"><span><Package size={22}/></span><h2>No assigned machines</h2><p>No active machine ownership record is connected to this account yet. Contact the company team if you believe a machine should be assigned to you.</p></div>}
    {selectedMachine && <section className="portal-workspace-panel">
      <header className="portal-workspace-heading"><div><span className="portal-eyebrow">MACHINE WORKSPACE</span><h2>{selectedMachine.name}</h2><p>{selectedMachine.location_description || "No location recorded."}</p><span className={`portal-status-pill ${selectedMachine.operational_status === "ACTIVE" ? "is-online" : "is-offline"}`}>{String(selectedMachine.operational_status || "ACTIVE").replaceAll("_", " ")}</span></div><button className="portal-icon-action" onClick={() => loadMachines()} aria-label="Refresh assigned machines" disabled={busy}><RefreshCw size={17}/></button></header>
      <section className="portal-data-panel owner-control-panel"><header><div><h3>Machine controls</h3><p>Pause sales when the machine should not accept new orders, resume them when it is ready, or mark it out of service when it needs attention. Status changes are recorded with the machine activity.</p></div><ShieldAlert size={17}/></header><div className="owner-control-actions">
        {selectedMachine.operational_status !== "ACTIVE" && <button type="button" className="portal-small-button" onClick={() => setOperationalStatus("ACTIVE")} disabled={controlBusy}><Play size={14}/> Resume sales</button>}
        {selectedMachine.operational_status !== "PAUSED" && <button type="button" className="portal-small-button" onClick={() => setOperationalStatus("PAUSED")} disabled={controlBusy}><Pause size={14}/> Pause sales</button>}
        {selectedMachine.operational_status !== "OUT_OF_SERVICE" && <button type="button" className="portal-small-button portal-danger-button" onClick={() => setOperationalStatus("OUT_OF_SERVICE")} disabled={controlBusy}><ShieldAlert size={14}/> Out of service</button>}
      </div></section>
      <section className="portal-data-panel owner-timeline-panel"><header><div><h3>Machine activity</h3><p>This machine activity history includes orders, dispense outcomes, machine signals, and owner control changes. Refresh to request the latest timeline when you need an up-to-date view.</p></div><button type="button" className="portal-icon-action" aria-label="Refresh machine activity" onClick={() => apiRequest(`/api/owner/machines/${selectedMachine.id}/timeline`, { token }).then(setTimeline).catch(requestError => setError(requestError.message || "Could not refresh machine activity."))}><RefreshCw size={15}/></button></header>{timeline.length ? <ol className="owner-timeline">{timeline.map(entry => <li key={entry.id} className={`owner-timeline-entry severity-${String(entry.severity).toLowerCase()}`}><span className="owner-timeline-dot"/><div><strong>{entry.title.replaceAll("_", " ")}</strong><small>{entry.detail}</small><time dateTime={entry.occurred_at}>{new Date(entry.occurred_at).toLocaleString()}</time></div></li>)}</ol> : <p className="portal-panel-empty">No machine activity has been recorded for this machine yet. New order, dispense, machine, and control events will appear here when available.</p>}</section>
      <div className="portal-quick-metrics">
        <article><span><Package size={16}/></span><div><small>CATALOG ITEMS</small><b>{catalog.length}</b></div></article>
        <article><span><Box size={16}/></span><div><small>PRODUCT RACKS</small><b>{inventory.length}</b></div></article>
        <article><span><Activity size={16}/></span><div><small>RECENT ORDERS</small><b>{orders.length}</b></div></article>
      </div>
      <div className="portal-data-grid">
        <section className="portal-data-panel portal-products-panel" id="owner-pricing"><header><div><h3>Products &amp; pricing</h3><p>Maintain the customer-facing catalog for this machine by updating product names, SKUs, descriptions, images, categories, prices, and availability. Save each change to keep the listing aligned with your current offering.</p></div></header>
          {catalog.length ? <div className="portal-record-list">{catalog.map(item => { const draft = catalogDrafts[item.product_id] || item; return <article className="portal-product-editor" key={item.product_id}>
            <div className="portal-product-editor-head"><div className="portal-product-thumb">{draft.image_data ? <img src={draft.image_data} alt="" /> : <Package size={20}/>}</div><div><strong>{item.name}</strong><span>Product rack · stock {item.available_quantity} / 15</span></div><span className={`portal-status-pill ${draft.is_active ? "is-online" : "is-offline"}`}>{draft.is_active ? "Active" : "Inactive"}</span></div>
            <div className="portal-product-fields"><label>Name<input value={draft.name || ""} onChange={event => setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, name: event.target.value } }))}/></label><label>SKU<input value={draft.sku || ""} onChange={event => setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, sku: event.target.value } }))}/></label><label>Price (ETB)<input type="number" min="0" step="0.01" value={catalogPrices[item.product_id] ?? draft.price} onChange={event => { setCatalogPrices(current => ({ ...current, [item.product_id]: event.target.value })); setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, price: event.target.value } })); }}/></label><label>Category<select value={draft.category_id || ""} onChange={event => setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, category_id: event.target.value } }))}>{categories.map(category => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label></div>
            <label className="portal-product-description">Description<textarea value={draft.description || ""} onChange={event => setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, description: event.target.value } }))}/></label><div className="portal-product-actions"><label className="portal-upload-button"><Upload size={14}/> Image<input type="file" accept="image/*" onChange={event => readProductImage(event, item.product_id)}/></label><label className="portal-check-label"><input type="checkbox" checked={Boolean(draft.is_active)} onChange={event => setCatalogDrafts(current => ({ ...current, [item.product_id]: { ...draft, is_active: event.target.checked } }))}/> Available</label><button type="button" className="portal-small-button" onClick={() => updateCatalog(item)}><Save size={14}/> Save</button><button type="button" className="portal-small-button portal-danger-button" onClick={() => deleteCatalogProduct(item)}><Trash2 size={14}/> Remove</button></div>
          </article>; })}</div> : <p className="portal-panel-empty">No catalog products configured.</p>}
        </section>
        <section className="portal-data-panel portal-add-product-panel"><header><div><h3>Add product</h3><p>Choose an empty rack bay and category, enter the product details used by the catalog, and add an image if one is available before saving the new item.</p></div><Plus size={17}/></header><form className="portal-product-form" onSubmit={addCatalogProduct}><div className="portal-product-fields"><label>Rack bay<select required value={productForm.slot_id} onChange={event => setProductForm(current => ({ ...current, slot_id: event.target.value }))}><option value="">Choose empty rack</option>{slots.filter(slot => !slot.product_id).map(slot => <option key={slot.id} value={slot.id}>{slot.slot_code}</option>)}</select></label><label>Category<select required value={productForm.category_id} onChange={event => setProductForm(current => ({ ...current, category_id: event.target.value }))}><option value="">Choose category</option>{categories.map(category => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label><label>Name<input required value={productForm.name} onChange={event => setProductForm(current => ({ ...current, name: event.target.value }))}/></label><label>SKU<input required value={productForm.sku} onChange={event => setProductForm(current => ({ ...current, sku: event.target.value }))}/></label><label>Price (ETB)<input required type="number" min="0" step="0.01" value={productForm.price} onChange={event => setProductForm(current => ({ ...current, price: event.target.value }))}/></label></div><label className="portal-product-description">Description<textarea value={productForm.description} onChange={event => setProductForm(current => ({ ...current, description: event.target.value }))}/></label><div className="portal-product-actions"><label className="portal-upload-button"><Upload size={14}/> Product image<input type="file" accept="image/*" onChange={event => readProductImage(event, "new")}/></label><button type="submit" className="portal-primary-button"><Plus size={14}/> Add product</button></div></form></section>
        <section className="portal-data-panel owner-rack-panel" id="owner-inventory"><header><div><h3>Product rack stock</h3><p>Each product rack has 15 single-item positions. Select an empty cell to load one item or a stocked cell to remove one; the displayed count helps you review the current rack layout before making a stock change.</p></div></header>
          {inventory.length ? <div className="owner-rack-list">{inventory.map(record => <article className="owner-rack-card" key={record.id}>
            <div className="owner-rack-card-head"><div><strong>{record.product_name || catalog.find(item => item.product_id === record.product_id)?.name || "Product"}</strong><span>{record.quantity} / 15 stocked · {record.reserved_quantity} reserved</span></div><span className="owner-rack-count">{record.available_quantity} available</span></div>
            <div className="owner-rack-grid" role="group" aria-label={`${record.product_name || "Product"} rack, 3 rows by 5 columns`}>
              {(record.cells || []).map(cell => { const key = `${record.id}:${cell.row_number}:${cell.column_number}`; return <button key={`${cell.row_number}-${cell.column_number}`} type="button" className={`owner-rack-cell ${cell.is_occupied ? "is-stocked" : "is-empty"}`} disabled={Boolean(rackBusy)} onClick={() => adjustRackCell(record, cell)} aria-label={`Row ${cell.row_number}, column ${cell.column_number}: ${cell.is_occupied ? "remove item" : "load item"}`} title={`Row ${cell.row_number}, column ${cell.column_number}`}><small>R{cell.row_number}·C{cell.column_number}</small><span>{rackBusy === key ? "…" : cell.is_occupied ? "●" : "+"}</span></button>; })}
            </div>
          </article>)}</div> : <p className="portal-panel-empty">No product racks configured.</p>}
        </section>
        <section className="portal-data-panel portal-orders-panel" id="owner-orders"><header><div><h3>Recent orders</h3><p>Review the most recent customer orders placed through this machine, including their order status and total amount.</p></div><Clock3 size={17}/></header>
          {orders.length ? <div className="portal-record-list">{orders.slice(0, 10).map(order => <article className="portal-order-row" key={order.id}><div><strong>{order.order_number}</strong><span>{String(order.status).replaceAll("_", " ")}</span></div><b>ETB {Number(order.total_amount).toFixed(2)}</b></article>)}</div> : <p className="portal-panel-empty">No orders for this machine yet.</p>}
        </section>
      </div>
    </section>}
  </section>;
}
