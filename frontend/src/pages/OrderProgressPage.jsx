import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, PackageCheck, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

const FAILED = new Set(["FAILED", "FAULT", "PARTIAL_FAILURE", "CANCELLED"]);

export default function OrderProgressPage() {
  const { orderId } = useParams();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { let active = true; let timer; const poll = async () => { try { const result = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/status`); if (active) { setOrder(result); setError(""); } } catch (e) { if (active) setError(e.message); } if (active) timer = setTimeout(poll, 2500); }; poll(); return () => { active = false; clearTimeout(timer); }; }, [orderId]);
  const items = order?.items || [];
  const statuses = items.map(item => (item.dispense_status || "QUEUED").toUpperCase());
  const failed = statuses.filter(status => FAILED.has(status)).length;
  const completed = statuses.filter(status => status === "COMPLETED").length;
  const finished = items.length > 0 && completed === items.length && items.every(item => item.sensor_confirmed === true);
  const review = order?.order_status === "PAYMENT_REVIEW";
  if (finished) return <section className="order-progress-screen"><div className="order-terminal success-terminal"><span className="terminal-icon"><CheckCircle2 size={42}/></span><span className="screen-kicker">ORDER COMPLETE · {order.order_number}</span><h1>Collect what you have.</h1><p>Pick it up at the collection area.</p><Link className="primary-touch-button" to="/" onClick={() => { sessionStorage.removeItem("smartvend-active-order"); sessionStorage.removeItem("smartvend-checkout-started"); }}>DONE <PackageCheck size={21}/></Link></div></section>;
  if (review || failed > 0) return <section className="order-progress-screen"><div className="order-terminal review-terminal"><span className="terminal-icon"><AlertTriangle size={42}/></span><span className="screen-kicker">{failed && completed ? "PARTIAL DISPENSE" : "ASSISTANCE NEEDED"} · {order?.order_number || "ORDER"}</span><h1>{review ? "We’re getting help." : failed && completed ? "Some items need help." : "Please ask for help."}</h1><p>{review ? "Payment confirmed. Show your order number to staff." : "Show your order number to staff."}</p><span className="order-ref">ORDER {order?.order_number || orderId}</span><SupportIssueForm orderId={orderId} orderNumber={order?.order_number}/></div></section>;
  return <section className="order-progress-screen"><div className="progress-heading"><h1>Dispensing</h1></div><div className="progress-card"><div className="progress-card-title"><b>ITEMS</b></div>{items.length ? <OrderItems items={items}/> : <div className="progress-empty">Loading...</div>}{error && <p className="progress-error">{error} · Retrying automatically.</p>}</div><div className="collect-reminder"><ShieldCheck size={20}/><span>Collect what you have after the sensor confirms delivery.</span></div></section>;
}

function SupportIssueForm({ orderId, orderNumber }) {
  const [form, setForm] = useState({ customer_name: "", customer_email: "", customer_phone: "", issue_type: "DISPENSE_FAILURE", description: "" });
  const [ticket, setTicket] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event) { event.preventDefault(); setBusy(true); setError(""); try { const result = await apiRequest("/api/support/tickets", { method: "POST", body: JSON.stringify({ ...form, order_id: orderId }) }); setTicket(result.ticket_number); } catch (e) { setError(e.message || "Could not submit the report."); } finally { setBusy(false); } }
  if (ticket) return <div className="support-confirmation"><CheckCircle2 size={20}/> Report <b>{ticket}</b> received. An admin must verify the failure before issuing a refund.</div>;
  return <form className="support-report-form" onSubmit={submit}><h2>Did the machine fail?</h2><p>Report this paid-order problem. Keep order <b>{orderNumber || orderId}</b>.</p><div className="support-report-fields"><label>Name<input value={form.customer_name} onChange={e => setForm({ ...form, customer_name: e.target.value })} required minLength="2" /></label><label>Email<input type="email" value={form.customer_email} onChange={e => setForm({ ...form, customer_email: e.target.value })} required /></label><label>Phone number<input type="tel" value={form.customer_phone} onChange={e => setForm({ ...form, customer_phone: e.target.value })} required minLength="7" maxLength="30" /></label></div><label>Problem<select value={form.issue_type} onChange={e => setForm({ ...form, issue_type: e.target.value })}><option value="DISPENSE_FAILURE">Machine did not dispense</option><option value="PARTIAL_DISPENSE">Only some items dispensed</option><option value="PAYMENT_PROBLEM">Payment completed but order failed</option><option value="OTHER">Other machine problem</option></select></label><label>Details<textarea value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} minLength="10" maxLength="2000" rows="3" required /></label>{error && <p className="payment-error">{error}</p>}<button className="secondary-touch-button" type="submit" disabled={busy}>{busy ? "SENDING..." : "REPORT PROBLEM"}</button></form>;
}

function OrderItems({ items }) { return <div className="dispense-items">{items.map((item, index) => <div className="dispense-item failed" key={`${item.product_name}-${index}`}><span className="dispense-item-icon"><AlertTriangle size={22}/></span><div><b>{item.product_name}</b><small>Quantity {item.quantity} · Needs help</small></div><span className="dispense-item-status">HELP</span></div>)}</div>; }
