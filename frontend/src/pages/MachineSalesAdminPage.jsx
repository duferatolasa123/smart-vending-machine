import { ArrowLeft, BadgeCheck, LifeBuoy, LogOut, Plus, Save, Tag } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";

const TOKEN_KEY = "smartvend-company-token";
const emptyForm = { model_code: "", name: "", description: "", price: "", currency: "ETB", image_key: "smartvend-compact", specifications: "" };

export default function MachineSalesAdminPage() {
  const token = sessionStorage.getItem(TOKEN_KEY) || "";
  const [listings, setListings] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadListings() {
    if (!token) return;
    try { setListings(await apiRequest("/api/company/sales/machines", { token })); } catch (requestError) { setError(requestError.message); }
  }

  useEffect(() => { loadListings(); }, []);

  function updateField(event) { setForm(current => ({ ...current, [event.target.name]: event.target.value })); }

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

  if (!token) return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading"><div><span className="portal-eyebrow">MACHINE SALES</span><h1>Sales <em>workspace.</em></h1><p>Prepare and publish machine listings for customers.</p></div><Link className="portal-secondary-action" to="/company"><ArrowLeft size={16}/> Company sign-in</Link></header>
    <div className="portal-access-gate"><span className="portal-gate-icon"><BadgeCheck size={23}/></span><div><h2>Company sign-in required</h2><p>Sign in through the company workspace before managing machine-sale listings.</p></div><Link className="portal-login-submit portal-gate-link" to="/company"><span>GO TO COMPANY SIGN-IN</span><ArrowLeft size={17}/></Link></div>
  </section>;

  return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading">
      <div><Link className="portal-secondary-action portal-back-action" to="/company"><ArrowLeft size={15}/> Company dashboard</Link><span className="portal-eyebrow portal-sales-kicker"><Tag size={13}/> MACHINE SALES MANAGEMENT</span><h1>Prepare machines for <em>sale.</em></h1><p>Add the model, price, imagery, and specifications customers need to make a confident decision.</p></div>
      <div className="portal-heading-actions"><Link className="portal-secondary-action" to="/company/support"><LifeBuoy size={16}/> Support queue</Link><button className="portal-icon-action" onClick={() => { sessionStorage.removeItem(TOKEN_KEY); window.location.href = "/company"; }} aria-label="Sign out"><LogOut size={17}/></button></div>
    </header>
    {error && <p className="portal-alert" role="alert">{error}</p>}{message && <p className="portal-success" role="status"><BadgeCheck size={18}/>{message}</p>}
    <div className="portal-sales-layout">
      <form className="portal-data-panel portal-sales-form" onSubmit={saveListing}>
        <header><div><span className="portal-eyebrow">LISTING DETAILS</span><h3>Create a machine listing</h3><p>Information here appears on the public machines page.</p></div><span className="portal-sales-form-icon"><Plus size={18}/></span></header>
        <div className="portal-sales-form-grid">
          <label>Model code<input name="model_code" value={form.model_code} onChange={updateField} placeholder="SMARTVEND-PRO" required /></label>
          <label>Machine name<input name="name" value={form.name} onChange={updateField} placeholder="SMARTVEND Pro" required /></label>
          <label>Price <small>ETB</small><input name="price" type="number" min="0" step="0.01" value={form.price} onChange={updateField} placeholder="50000" required /></label>
          <label>Product image<select name="image_key" value={form.image_key} onChange={updateField}><option value="smartvend-compact">SMARTVEND Compact</option><option value="smartvend-pro">SMARTVEND Pro</option></select></label>
        </div>
        <label className="portal-sales-wide-field">Description<textarea name="description" value={form.description} onChange={updateField} placeholder="Describe the machine, its best uses, and what is included…" required /></label>
        <label className="portal-sales-wide-field">Specifications <small>Enter one item per line in Key=Value format.</small><textarea name="specifications" value={form.specifications} onChange={updateField} placeholder={'Capacity=Configurable product layout\nPayment=Cashless checkout ready\nSupport=Company setup included'} /></label>
        <button className="portal-login-submit" type="submit" disabled={busy}><span>{busy ? "SAVING LISTING..." : "SAVE MACHINE LISTING"}</span><Save size={17}/></button>
      </form>
      <section className="portal-sales-published">
        <div className="portal-section-heading"><div><span className="portal-eyebrow">PUBLIC CATALOG</span><h2>Published listings</h2></div><span className="portal-section-count">{listings.length} total</span></div>
        {listings.length ? <div className="portal-sales-listing-grid">{listings.map(listing => <article className="portal-sales-listing" key={listing.id}>
          <div className="portal-sales-listing-art"><span><Tag size={21}/></span><small>{listing.model_code}</small></div>
          <div className="portal-sales-listing-body"><div className="portal-sales-listing-top"><span className={`portal-status-pill ${listing.is_published ? "is-online" : "is-offline"}`}><i/>{listing.is_published ? "Published" : "Draft"}</span><span>{listing.currency}</span></div><h3>{listing.name}</h3><p>{listing.description}</p><strong>{listing.currency} {Number(listing.price).toLocaleString()}</strong></div>
        </article>)}</div> : <div className="portal-empty-state"><span><Tag size={22}/></span><h2>No sale listings yet</h2><p>Your saved machine models will appear here.</p></div>}
      </section>
    </div>
  </section>;
}
