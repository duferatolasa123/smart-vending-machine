import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, CheckCircle2, Clock3, CreditCard, LifeBuoy, LogOut, RefreshCw, Search, ShieldCheck, TicketCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";
import { CompanyNavigation } from "../components/PortalNavigation";

const TOKEN_KEY = "smartvend-company-token";
const STATUSES = ["OPEN", "UNDER_REVIEW", "REFUND_PENDING", "REFUNDED", "REJECTED"];
const STATUS_LABELS = {
  OPEN: "Open",
  UNDER_REVIEW: "Under review",
  REFUND_PENDING: "Refund pending",
  REFUNDED: "Refunded",
  REJECTED: "Rejected",
};

function statusClass(status) {
  return `status-${String(status || "open").toLowerCase().replaceAll("_", "-")}`;
}

function formatDate(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleString();
}

function formatAmount(value, currency) {
  const amount = Number(value);
  return `${Number.isFinite(amount) ? amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : value} ${currency || "ETB"}`;
}

export default function SupportTicketsPage() {
  const [tickets, setTickets] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [status, setStatus] = useState("OPEN");
  const [adminNote, setAdminNote] = useState("");
  const [refundReference, setRefundReference] = useState("");
  const [query, setQuery] = useState("");
  const [filterStatus, setFilterStatus] = useState("ALL");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const token = sessionStorage.getItem(TOKEN_KEY) || "";

  async function loadTickets() {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/company/support/tickets", { token });
      setTickets(result);
      if (result.length && !result.some(ticket => ticket.id === selectedId)) selectTicket(result[0]);
      if (!result.length) setSelectedId("");
    } catch (requestError) {
      setError(requestError.message || "Could not load support tickets.");
    } finally {
      setBusy(false);
    }
  }

  function selectTicket(ticket) {
    setSelectedId(ticket.id);
    setStatus(ticket.status);
    setAdminNote(ticket.admin_note || "");
    setRefundReference(ticket.refund_reference || "");
    setNotice("");
  }

  useEffect(() => { loadTickets(); }, []);

  async function saveTicket(event) {
    event.preventDefault();
    if (!selectedId) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await apiRequest(`/api/company/support/tickets/${selectedId}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ status, admin_note: adminNote, refund_reference: refundReference || null }),
      });
      setTickets(current => current.map(ticket => ticket.id === updated.id ? updated : ticket));
      selectTicket(updated);
      setNotice(`Ticket ${updated.ticket_number} updated successfully.`);
    } catch (requestError) {
      setError(requestError.message || "Could not update support ticket.");
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    sessionStorage.removeItem(TOKEN_KEY);
    window.location.href = "/company";
  }

  const selected = tickets.find(ticket => ticket.id === selectedId);
  const openCount = tickets.filter(ticket => ticket.status === "OPEN").length;
  const reviewCount = tickets.filter(ticket => ticket.status === "UNDER_REVIEW").length;
  const refundCount = tickets.filter(ticket => ticket.status === "REFUND_PENDING").length;
  const filteredTickets = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return tickets.filter(ticket => {
      const matchesStatus = filterStatus === "ALL" || ticket.status === filterStatus;
      const matchesQuery = !normalizedQuery || [ticket.ticket_number, ticket.customer_name, ticket.customer_email, ticket.order_id]
        .some(value => String(value || "").toLowerCase().includes(normalizedQuery));
      return matchesStatus && matchesQuery;
    });
  }, [tickets, query, filterStatus]);

  if (!token) return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading"><div><span className="portal-eyebrow">CUSTOMER CARE</span><h1>Support <em>desk.</em></h1><p>Review reports and keep customer cases moving.</p></div><Link className="portal-secondary-action" to="/company"><ArrowLeft size={16}/> Back to company sign-in</Link></header>
    <div className="portal-access-gate"><span className="portal-gate-icon"><ShieldCheck size={23}/></span><div><h2>Company sign-in required</h2><p>Sign in to your company workspace before reviewing customer reports.</p></div><Link className="portal-login-submit portal-gate-link" to="/company"><span>GO TO COMPANY SIGN-IN</span><ArrowLeft size={17}/></Link></div>
  </section>;

  return <section className="page portal-page portal-dashboard portal-tone-company">
    <header className="portal-page-heading">
      <div><span className="portal-eyebrow">CUSTOMER CARE · CASE MANAGEMENT</span><h1>Support <em>desk.</em></h1><p>Review paid-order issues, document decisions, and record verified refund outcomes.</p></div>
      <div className="portal-heading-actions">
        <button className="portal-icon-action" onClick={loadTickets} aria-label="Refresh support tickets" disabled={busy}><RefreshCw size={17}/></button>
        <button className="portal-icon-action" onClick={logout} aria-label="Sign out"><LogOut size={17}/></button>
      </div>
    </header>
    <CompanyNavigation />

    {error && <p className="portal-alert" role="alert">{error}</p>}
    {notice && <p className="portal-success" role="status"><CheckCircle2 size={18}/>{notice}</p>}

    <div className="portal-metric-grid portal-support-metrics">
      <article className="portal-metric-card"><span className="portal-metric-icon"><LifeBuoy size={19}/></span><small>ALL CASES</small><strong>{tickets.length}</strong><span>customer reports received</span></article>
      <article className="portal-metric-card"><span className="portal-metric-icon portal-metric-warm"><TicketCheck size={19}/></span><small>OPEN</small><strong>{openCount}</strong><span>awaiting review</span></article>
      <article className="portal-metric-card"><span className="portal-metric-icon portal-metric-cool"><Clock3 size={19}/></span><small>IN PROGRESS</small><strong>{reviewCount + refundCount}</strong><span>under review or refund pending</span></article>
    </div>

    <div className="portal-support-toolbar">
      <div className="portal-section-heading"><div><span className="portal-eyebrow">CASE INBOX</span><h2>Customer reports</h2></div><span className="portal-section-count">{busy ? "Updating…" : `${filteredTickets.length} shown`}</span></div>
      <div className="portal-support-filters">
        <label className="portal-support-search"><Search size={16}/><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search ticket, customer, or order" aria-label="Search support tickets" /></label>
        <label className="portal-filter-select"><span className="portal-visually-hidden">Filter by status</span><select value={filterStatus} onChange={event => setFilterStatus(event.target.value)}><option value="ALL">All statuses</option>{STATUSES.map(value => <option key={value} value={value}>{STATUS_LABELS[value]}</option>)}</select></label>
      </div>
    </div>

    {!tickets.length && !busy ? <div className="portal-empty-state"><span><LifeBuoy size={22}/></span><h2>No customer reports yet</h2><p>Paid-order machine issues will appear here after a customer submits a report.</p></div> : <div className="portal-support-layout">
      <section className="portal-ticket-inbox" aria-label="Support ticket list">
        {filteredTickets.length ? filteredTickets.map(ticket => <button className={`portal-ticket-card ${ticket.id === selectedId ? "is-selected" : ""}`} key={ticket.id} onClick={() => selectTicket(ticket)}>
          <div className="portal-ticket-card-top"><span className="portal-ticket-number">{ticket.ticket_number}</span><span className={`portal-ticket-status ${statusClass(ticket.status)}`}>{STATUS_LABELS[ticket.status] || ticket.status}</span></div>
          <strong>{ticket.customer_name || "Payer details unavailable"}</strong>
          <span className="portal-ticket-issue">{String(ticket.issue_type).replaceAll("_", " ").toLowerCase()}</span>
          <div className="portal-ticket-card-bottom"><span>{formatDate(ticket.created_at)}</span><b>{formatAmount(ticket.requested_amount, ticket.currency)}</b></div>
        </button>) : <div className="portal-inbox-empty">No reports match those filters.</div>}
      </section>

      {selected ? <form className="portal-case-panel" onSubmit={saveTicket}>
        <header className="portal-case-heading">
          <div><span className="portal-eyebrow">CASE DETAILS</span><h2>{selected.ticket_number}</h2><p>Submitted {formatDate(selected.created_at)}</p></div>
          <span className={`portal-ticket-status ${statusClass(selected.status)}`}>{STATUS_LABELS[selected.status] || selected.status}</span>
        </header>
        <div className="portal-case-customer"><span className="portal-customer-avatar">{String(selected.customer_name || "C").slice(0, 1).toUpperCase()}</span><div><strong>{selected.customer_name || "Payer details unavailable"}</strong>{selected.customer_email && <span>{selected.customer_email}</span>}{selected.customer_phone && <span>{selected.customer_phone}</span>}</div></div>
        <div className="portal-case-order"><span><CreditCard size={16}/> Related order</span><b>{selected.order_id}</b></div>
        <div className="portal-case-summary"><span className="portal-case-label">REPORTED ISSUE</span><h3>{String(selected.issue_type).replaceAll("_", " ").toLowerCase()}</h3><p>{selected.description}</p></div>
        <div className="portal-refund-callout"><span>Requested refund</span><strong>{formatAmount(selected.requested_amount, selected.currency)}</strong></div>
        <div className="portal-case-fields">
          <label>Case status<select value={status} onChange={event => setStatus(event.target.value)}>{STATUSES.map(value => <option key={value} value={value}>{STATUS_LABELS[value]}</option>)}</select></label>
          <label>Internal note<textarea value={adminNote} onChange={event => setAdminNote(event.target.value)} rows="3" placeholder="Record the review and next steps…" /></label>
          <label>Refund provider reference <small>Required before marking a case refunded.</small><input value={refundReference} onChange={event => setRefundReference(event.target.value)} placeholder="Enter the provider reference" /></label>
        </div>
        <button className="portal-login-submit portal-save-case" type="submit" disabled={busy}><span>{busy ? "SAVING CASE..." : "SAVE CASE UPDATE"}</span><CheckCircle2 size={17}/></button>
      </form> : <div className="portal-case-placeholder"><span><TicketCheck size={23}/></span><h2>Select a customer report</h2><p>Choose a case from the inbox to review its details and update its status.</p></div>}
    </div>}
  </section>;
}
