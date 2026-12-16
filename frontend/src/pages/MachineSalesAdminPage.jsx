import { ArrowLeft, BadgeCheck, LogOut, Plus, Save, Tag, Trash2, Upload, UserRound, UserX } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";
import { CompanyNavigation } from "../components/PortalNavigation";
import { machineCatalog } from "../data/machineCatalog";

const TOKEN_KEY = "smartvend-company-token";
const emptyForm = { model_code: "", name: "", description: "", price: "", currency: "ETB", image_key: "smartvend-compact", image_data: "", specifications: "" };

export default function MachineSalesAdminPage() {
  const token = sessionStorage.getItem(TOKEN_KEY) || "";
  const [listings, setListings] = useState([]);
  const [ownership, setOwnership] = useState([]);
  const [ownerDrafts, setOwnerDrafts] = useState({});
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadListings() {
    if (!token) return;
    try {
      const [nextListings, nextOwnership] = await Promise.all([
        apiRequest("/api/company/sales/machines", { token }),
        apiRequest("/api/company/ownership", { token }),
      ]);
      setListings(nextListings);
      setOwnership(nextOwnership);
    } catch (requestError) { setError(requestError.message); }
  }

  useEffect(() => { loadListings(); }, []);

  function updateField(event) { setForm(current => ({ ...current, [event.target.name]: event.target.value })); }

  function updateImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith("image/")) { setError("Please choose an image file."); return; }
    if (file.size > 1_500_000) { setError("Please choose an image smaller than 1.5 MB."); return; }
    const reader = new FileReader();
    reader.onload = () => setForm(current => ({ ...current, image_data: reader.result }));
    reader.readAsDataURL(file);
  }

  async function saveListing(event) {
    event.preventDefault();
    setBusy(true); setError(""); setMessage("");
    const specifications = Object.fromEntries(form.specifications.split("\n").map(line => line.split("=")).filter(parts => parts.length >= 2).map(([key, ...value]) => [key.trim(), value.join("=").trim()]));
    try {
      await apiRequest("/api/company/sales/machines", { method: "POST", token, body: JSON.stringify({ ...form, price: Number(form.price), specifications }) });
      setForm(emptyForm); setMessage("Machine sale listing saved."); await loadListings();
    } catch (requestError) { setError(requestError.message || "Could not save listing."); }
    finally { setBusy(false); }
  }

  function updateOwnerDraft(machineId, field, value) {
    setOwnerDrafts(current => ({ ...current, [machineId]: { ...current[machineId], [field]: value } }));
  }

  async function assignOwner(machine) {
    const draft = ownerDrafts[machine.machine_id] || {};
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await apiRequest(`/api/company/machines/${machine.machine_id}/owner`, { method: "POST", token, body: JSON.stringify({ owner_name: draft.owner_name, owner_email: draft.owner_email }) });
      setMessage(result.activation_token ? `Owner assigned. Share this activation token securely: ${result.activation_token}` : "Owner assigned successfully.");
      await loadListings();
    } catch (requestError) { setError(requestError.message || "Could not assign owner."); }
    finally { setBusy(false); }
  }

  async function unassignOwner(machine) {
    if (!window.confirm(`Unassign ${machine.owner_name || "the current owner"} from ${machine.machine_name}?`)) return;
    setBusy(true); setError(""); setMessage("");
    try { await apiRequest(`/api/company/machines/${machine.machine_id}/owner`, { method: "DELETE", token }); setMessage("Machine owner unassigned."); await loadListings(); }
    catch (requestError) { setError(requestError.message || "Could not unassign owner."); }
    finally { setBusy(false); }
  }

  async function deleteListing(listing) {
    if (!window.confirm(`Remove ${listing.name} from the public sales catalog? The physical machine will not be deleted.`)) return;
    setBusy(true); setError(""); setMessage("");
    try {
      await apiRequest(`/api/company/sales/machines/${listing.id}`, { method: "DELETE", token });
      setMessage("Machine removed from the public sales catalog.");
      await loadListings();
    } catch (requestError) { setError(requestError.message || "Could not remove the machine listing."); }
    finally { setBusy(false); }
  }

  if (!token) return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading"><div><span className="portal-eyebrow">MACHINE SALES</span><h1>Sales <em>workspace.</em></h1><p>Prepare and publish machine listings for customers.</p></div><Link className="portal-secondary-action" to="/company"><ArrowLeft size={16}/> Company sign-in</Link></header>
    <div className="portal-access-gate"><span className="portal-gate-icon"><BadgeCheck size={23}/></span><div><h2>Company sign-in required</h2><p>Sign in through the company workspace before managing machine-sale listings.</p></div><Link className="portal-login-submit portal-gate-link" to="/company"><span>GO TO COMPANY SIGN-IN</span><ArrowLeft size={17}/></Link></div>
  </section>;

  return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading">
      <div><span className="portal-eyebrow portal-sales-kicker"><Tag size={13}/> MACHINE SALES MANAGEMENT</span><h1>Prepare machines for <em>sale.</em></h1><p>Add the model, price, imagery, and specifications customers need to make a confident decision.</p></div>
      <div className="portal-heading-actions"><button className="portal-icon-action" onClick={() => { sessionStorage.removeItem(TOKEN_KEY); window.location.href = "/company"; }} aria-label="Sign out"><LogOut size={17}/></button></div>
    </header>
    <CompanyNavigation />
    {error && <p className="portal-alert" role="alert">{error}</p>}{message && <p className="portal-success" role="status"><BadgeCheck size={18}/>{message}</p>}
    <div className="portal-sales-layout">
      <form className="portal-data-panel portal-sales-form" onSubmit={saveListing}>
        <header><div><span className="portal-eyebrow">LISTING DETAILS</span><h3>Create a machine listing</h3><p>Information here appears on the public machines page.</p></div><span className="portal-sales-form-icon"><Plus size={18}/></span></header>
        <div className="portal-sales-form-grid">
          <label>Model code<input name="model_code" value={form.model_code} onChange={updateField} placeholder="SMARTVEND-PRO" required /></label>
          <label>Machine name<input name="name" value={form.name} onChange={updateField} placeholder="SMARTVEND Pro" required /></label>
          <label>Price <small>ETB</small><input name="price" type="number" min="0" step="0.01" value={form.price} onChange={updateField} placeholder="50000" required /></label>
          <label>Fallback image style<select name="image_key" value={form.image_key} onChange={updateField}><option value="smartvend-compact">SMARTVEND Compact</option><option value="smartvend-pro">SMARTVEND Pro</option></select></label>
        </div>
        <label className="portal-sales-wide-field">Upload machine image <small>PNG, JPG, or WEBP up to 1.5 MB.</small><span className="portal-upload-control"><Upload size={16}/><input type="file" accept="image/png,image/jpeg,image/webp" onChange={updateImage} /></span></label>
        {form.image_data && <img className="portal-sales-image-preview" src={form.image_data} alt="Selected machine preview" />}
        <label className="portal-sales-wide-field">Description<textarea name="description" value={form.description} onChange={updateField} placeholder="Describe the machine, its best uses, and what is included…" required /></label>
        <label className="portal-sales-wide-field">Specifications <small>Enter one item per line in Key=Value format.</small><textarea name="specifications" value={form.specifications} onChange={updateField} placeholder={'Capacity=Configurable product layout\nPayment=Cashless checkout ready\nSupport=Company setup included'} /></label>
        <button className="portal-login-submit" type="submit" disabled={busy}><span>{busy ? "SAVING LISTING..." : "SAVE MACHINE LISTING"}</span><Save size={17}/></button>
      </form>
      <section className="portal-sales-published">
        <div className="portal-section-heading"><div><span className="portal-eyebrow">PUBLIC CATALOG</span><h2>Published listings</h2></div><span className="portal-section-count">{listings.length} total</span></div>
        {listings.length ? <div className="portal-sales-listing-grid">{listings.map(listing => <article className="portal-sales-listing" key={listing.id}>
          <div className="portal-sales-listing-art">{(listing.image_data || machineCatalog.find(item => item.id === listing.image_key)?.image) ? <img src={listing.image_data || machineCatalog.find(item => item.id === listing.image_key)?.image} alt={`${listing.name} machine`} /> : <span><Tag size={21}/></span>}<small>{listing.model_code}</small></div>
          <div className="portal-sales-listing-body"><div className="portal-sales-listing-top"><span className={`portal-status-pill ${listing.is_published ? "is-online" : "is-offline"}`}><i/>{listing.is_machine_record ? "Registered machine" : listing.is_published ? "Published" : "Draft"}</span><span>{listing.currency}</span></div><h3>{listing.name}</h3><p>{listing.description}</p><strong>{Number(listing.price) > 0 ? `${listing.currency} ${Number(listing.price).toLocaleString()}` : "Contact for price"}</strong><button className="portal-delete-listing" type="button" onClick={() => deleteListing(listing)} disabled={busy}><Trash2 size={14}/> REMOVE FROM SALES</button></div>
        </article>)}</div> : <div className="portal-empty-state"><span><Tag size={22}/></span><h2>No sale listings yet</h2><p>Your saved machine models will appear here.</p></div>}
      </section>
    </div>
    <section className="portal-data-panel portal-ownership-panel">
      <header><div><span className="portal-eyebrow">MANUFACTURER CONTROL</span><h3>Machine ownership</h3><p>Assign an owner when a machine is sold, or release it back to the available pool.</p></div><UserRound size={19}/></header>
      <div className="portal-ownership-grid">{ownership.map(machine => <article className="portal-ownership-card" key={machine.machine_id}>
        <div className="portal-machine-card-top"><div><span className="portal-machine-code">{machine.machine_code}</span><h3>{machine.machine_name}</h3></div><span className={`portal-status-pill ${machine.ownership_status === "AVAILABLE" ? "is-online" : "is-offline"}`}><i/>{machine.ownership_status}</span></div>
        {machine.owner_email ? <><p className="portal-owner-detail"><b>{machine.owner_name}</b><span>{machine.owner_email}</span></p><button className="portal-secondary-action portal-owner-action" type="button" onClick={() => unassignOwner(machine)} disabled={busy}><UserX size={15}/> UNASSIGN OWNER</button></> : <div className="portal-owner-form"><input placeholder="Owner full name" value={ownerDrafts[machine.machine_id]?.owner_name || ""} onChange={event => updateOwnerDraft(machine.machine_id, "owner_name", event.target.value)} /><input type="email" placeholder="Owner email" value={ownerDrafts[machine.machine_id]?.owner_email || ""} onChange={event => updateOwnerDraft(machine.machine_id, "owner_email", event.target.value)} /><button className="portal-login-submit" type="button" onClick={() => assignOwner(machine)} disabled={busy || !ownerDrafts[machine.machine_id]?.owner_name || !ownerDrafts[machine.machine_id]?.owner_email}><span>ASSIGN OWNER</span><UserRound size={15}/></button></div>}
      </article>)}</div>
    </section>
  </section>;
}
