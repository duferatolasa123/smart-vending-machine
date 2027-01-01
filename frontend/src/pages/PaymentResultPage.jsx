import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock3, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

export default function PaymentResultPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const orderId = searchParams.get("order_id");
  const [state, setState] = useState("checking");

  useEffect(() => {
    let active = true;
    async function check() {
      if (!orderId) { setState("unknown"); return; }
      sessionStorage.setItem("smartvend-active-order", JSON.stringify({ orderId, status: "VERIFYING" }));
      sessionStorage.setItem("smartvend-checkout-started", "true");
      try {
        await apiRequest("/api/payments/chapa/verify", {
          method: "POST",
          body: JSON.stringify({ order_id: orderId }),
        });
        const result = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/status`);
        if (!active) return;
        if (result.payment_status === "SUCCESS" || ["PAID", "COMPLETED", "PAYMENT_REVIEW", "REFUND_PENDING", "REFUNDED"].includes(String(result.order_status || "").toUpperCase())) {
          const current = JSON.parse(sessionStorage.getItem("smartvend-active-order") || "{}");
          sessionStorage.setItem("smartvend-active-order", JSON.stringify({ ...current, orderId, status: result.order_status }));
          navigate(`/order/${encodeURIComponent(orderId)}`, { replace: true });
          return;
        }
        setState(result.order_status === "PAID" ? "paid" : result.order_status === "PAYMENT_REVIEW" ? "review" : "pending");
      } catch { if (active) setState("pending"); }
    }
    check();
    return () => { active = false; };
  }, [orderId, navigate]);

  const paid = state === "paid";
  const review = state === "review";
  const Icon = paid ? CheckCircle2 : review ? AlertTriangle : Clock3;
  const title = paid ? "Payment confirmed" : review ? "Ask for help" : state === "checking" ? "Checking payment" : "Payment pending";
  const message = paid
    ? "Your payment was confirmed. Continue to the order-status screen to follow the preparation and dispensing updates, and keep your order number available in case staff need to help."
    : review
      ? "Your payment needs a staff review before the order can continue. Show the order number below to the location staff so they can find the transaction and assist you."
      : state === "checking"
        ? "We are checking the latest response from the payment provider. Keep this page open for a moment, then continue to the order status when the result is available."
        : "The payment result has not been confirmed yet. Continue to the order-status screen to check again, and do not start a second payment for the same order unless staff advises you to.";

  return <div className="payment-result-page"><div className="payment-result-card">
    <span className={`result-icon ${paid ? "paid" : review ? "review" : "pending"}`}><Icon size={38}/></span>
    <h1>{title}</h1>
    <p aria-live="polite">{message}</p>
    {orderId && <div className="result-reference"><small>ORDER</small><b>{orderId}</b></div>}
    {orderId && state === "pending" && <button type="button" className="secondary-touch-button" onClick={() => window.location.reload()}>CHECK PAYMENT AGAIN</button>}
  </div></div>;
}
