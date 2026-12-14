import { useEffect, useState } from "react";
import { CheckCircle2, LogOut, RefreshCw, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";

const TOKEN_KEY = "smartvend-company-token";
const STATUSES = ["OPEN", "UNDER_REVIEW", "REFUND_PENDING", "REFUNDED", "REJECTED"];

export default function SupportTicketsPage() {
  const [tickets, setTickets] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [status, setStatus] = useState("OPEN");
  const [adminNote, setAdminNote] = useState("");
  const [refundReference, setRefundReference] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const token = sessionStorage.getItem(TOKEN_KEY) || "";

  async function loadTickets() {
    if (!token) return;
    setBusy(true); setError("");
    try {
      const result = await apiRequest("/api/company/support/tickets", { token });
      setTickets(result);
      if (result.length && !result.some(ticket => ticket.id === selectedId)) selectTicket(result[0]);
    } catch (requestError) { setError(requestError.message || "Could not load support tickets."); }
    finally { setBusy(false); }
  }

  function selectTicket(ticket) {
    setSelectedId(ticket.id); setStatus(ticket.status); setAdminNote(ticket.admin_note || ""); setRefundReference(ticket.refund_reference || ""); setNotice("");
  }

  useEffect(() => { loadTickets(); }, []);

  async function saveTicket(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const updated = await apiRequest(`/api/company/support/tickets/${selectedId}`, { method: "PATCH", token, body: JSON.stringify({ status, admin_note: adminNote, refund_reference: refundReference || null }) });
      setTickets(current => current.map(ticket => ticket.id === updated.id ? updated : ticket)); selectTicket(updated); setNotice(`Ticket ${updated.ticket_number} updated.`);
    } catch (requestError) { setError(requestError.message || "Could not update support ticket."); }
    finally { setBusy(false); }
  }

  function logout() { sessionStorage.removeItem(TOKEN_KEY); window.location.href = "/company"; }

  if (!token) return <section className="page admin-page"><div className="admin-notice"><h2>Company sign-in required</h2><p>Sign in to the company dashboard before reviewing customer reports.</p><Link className="primary-touch-button" to="/company">GO TO COMPANY SIGN-IN</Link></div></section>;
  const selected = tickets.find(ticket => ticket.id === selectedId);
  return <section className="page admin-page">
    <div className="admin-heading"><div><span className="eyebrow">CUSTOMER CARE</span><h1>Support <em>queue.</em></h1><p>Review paid-order failures and record the verified refund outcome.</p></div><div className="company-actions"><Link className="secondary-touch-button" to="/company">MACHINE STATUS</Link><button className="header-home" onClick={loadTickets} aria-label="Refresh support tickets"><RefreshCw size={18}/></button><button className="header-home" onClick={logout} aria-label="Sign out"><LogOut size={18}/></button></div></div>
    {error && <p className="payment-error" role="alert">{error}</p>}{notice && <p className="support-confirmation" role="status"><CheckCircle2 size={18}/>{notice}</p>}
    {!tickets.length && !busy ? <div className="admin-notice"><h2>No customer reports</h2><p>Paid-order machine failures will appear here after a customer submits a report.</p></div> : <div className="support-ticket-layout">
      <div className="support-ticket-list">{tickets.map(ticket => <button className={`support-ticket-row ${ticket.id === selectedId ? "selected" : ""}`} key={ticket.id} onClick={() => selectTicket(ticket)}><strong>{ticket.ticket_number}</strong><span>{ticket.status.replaceAll("_", " ")}</span><small>{ticket.requested_amount} {ticket.currency} · {new Date(ticket.created_at).toLocaleString()}</small></button>)}</div>
      {selected && <form className="support-ticket-editor" onSubmit={saveTicket}><div className="support-ticket-meta"><ShieldCheck size={20}/><div><b>{selected.ticket_number}</b><span>Order {selected.order_id}</span></div></div><p><b>{selected.customer_name}</b> · {selected.customer_email}</p><p><b>Problem:</b> {selected.issue_type.replaceAll("_", " ")}</p><p className="support-ticket-description">{selected.description}</p><p className="support-refund-amount">Requested refund: <strong>{selected.requested_amount} {selected.currency}</strong></p><label>Status<select value={status} onChange={event => setStatus(event.target.value)}>{STATUSES.map(value => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></label><label>Admin note<textarea value={adminNote} onChange={event => setAdminNote(event.target.value)} rows="4" /></label><label>Refund provider reference<input value={refundReference} onChange={event => setRefundReference(event.target.value)} placeholder="Required before REFUNDED" /></label><button className="primary-touch-button" type="submit" disabled={busy}>{busy ? "SAVING..." : "SAVE CASE UPDATE"}</button></form>}
    </div>}
  </section>;
}
