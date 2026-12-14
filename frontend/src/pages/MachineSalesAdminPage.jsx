import { ArrowLeft, LogOut, Plus, Save, Tag } from "lucide-react";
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

  if (!token) return <section className="page admin-page"><h1>Company sign-in required.</h1><p>Sign in through the company dashboard before managing machine-sale listings.</p><Link className="primary-touch-button" to="/company">GO TO COMPANY LOGIN</Link></section>;

  return <section className="page admin-page">
    <div className="admin-heading"><div><Link className="public-info-back" to="/company"><ArrowLeft size={15}/> Company dashboard</Link><span className="eyebrow"><Tag size={13}/> MACHINE SALES MANAGEMENT</span><h1>Prepare machines for <em>sale.</em></h1><p>Add the model, price, image, and specifications customers will see.</p></div><button className="header-home" onClick={() => { sessionStorage.removeItem(TOKEN_KEY); window.location.href = "/company"; }} aria-label="Sign out"><LogOut size={18}/></button></div>
    <form className="machine-sales-admin-form" onSubmit={saveListing}>
      <div className="sales-form-grid"><label>Model code<input name="model_code" value={form.model_code} onChange={updateField} placeholder="SMARTVEND-PRO" required /></label><label>Machine name<input name="name" value={form.name} onChange={updateField} placeholder="SMARTVEND Pro" required /></label><label>Price (ETB)<input name="price" type="number" min="0" step="0.01" value={form.price} onChange={updateField} placeholder="50000" required /></label><label>Image<select name="image_key" value={form.image_key} onChange={updateField}><option value="smartvend-compact">SMARTVEND Compact image</option><option value="smartvend-pro">SMARTVEND Pro image</option></select></label></div>
      <label>Description<textarea name="description" value={form.description} onChange={updateField} placeholder="Describe this vending machine..." required /></label>
      <label>Specifications <small>One per line using Key=Value</small><textarea name="specifications" value={form.specifications} onChange={updateField} placeholder={'Capacity=Configurable product layout\nPayment=Cashless checkout ready\nSupport=Company setup included'} /></label>
      {error && <p className="payment-error" role="alert">{error}</p>}{message && <p className="sales-success" role="status">{message}</p>}
      <button className="primary-touch-button" type="submit" disabled={busy}>{busy ? "SAVING..." : <><Save size={17}/> SAVE MACHINE LISTING</>}</button>
    </form>
    <div className="admin-notice"><h2>Published listings</h2>{listings.length ? listings.map(listing => <p key={listing.id}><strong>{listing.name}</strong> · {listing.currency} {Number(listing.price).toLocaleString()} · {listing.is_published ? "Published" : "Draft"}</p>) : <p>No sale listings yet.</p>}</div>
  </section>;
}
