import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock3, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

export default function PaymentResultPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const orderId = searchParams.get("order_id");
  const [state, setState] = useState("checking");
  const [retryKey, setRetryKey] = useState(0);
  const [verificationError, setVerificationError] = useState("");

  useEffect(() => {
    let active = true;
    let timeoutId;
    const paidOrderStatuses = new Set(["PAID", "COMPLETED", "PAYMENT_REVIEW", "REFUND_PENDING", "REFUNDED"]);

    async function check() {
      if (!orderId) { setState("unknown"); return; }
      sessionStorage.setItem("smartvend-active-order", JSON.stringify({ orderId, status: "VERIFYING" }));
      sessionStorage.setItem("smartvend-checkout-started", "true");

      let verification = null;
      let currentVerificationError = "";
      try {
        verification = await apiRequest("/api/payments/chapa/verify", {
          method: "POST",
          body: JSON.stringify({ order_id: orderId }),
        });
      } catch (requestError) {
        // A transient provider/network error must not hide an already-verified
        // payment. Always read the server's latest local order state below.
        currentVerificationError = requestError.message || "Could not reach payment verification.";
      }
      if (active) setVerificationError(currentVerificationError);

      if (verification?.paid === true || verification?.payment_status === "SUCCESS") {
        const current = JSON.parse(sessionStorage.getItem("smartvend-active-order") || "{}");
        const verifiedStatus = verification.order_status || "PAID";
        sessionStorage.setItem("smartvend-active-order", JSON.stringify({ ...current, orderId, status: verifiedStatus }));
        navigate(`/order/${encodeURIComponent(orderId)}`, { replace: true });
        return;
      }

      try {
        const result = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/status`);
        if (!active) return;
        const orderStatus = String(result.order_status || "").toUpperCase();
        if (result.payment_status === "SUCCESS" || paidOrderStatuses.has(orderStatus)) {
          const current = JSON.parse(sessionStorage.getItem("smartvend-active-order") || "{}");
          sessionStorage.setItem("smartvend-active-order", JSON.stringify({ ...current, orderId, status: orderStatus || "PAID" }));
          navigate(`/order/${encodeURIComponent(orderId)}`, { replace: true });
          return;
        }
        if (result.payment_status === "FAILED" || orderStatus === "PAYMENT_FAILED") {
          setState("failed");
        } else if (currentVerificationError) {
          setState("verification-error");
        } else {
          setState("pending");
        }
      } catch {
        if (active) setState(currentVerificationError ? "verification-error" : "pending");
      }

      if (active) timeoutId = window.setTimeout(check, 3500);
    }
    check();
    return () => { active = false; window.clearTimeout(timeoutId); };
  }, [orderId, navigate, retryKey]);

  const paid = state === "paid";
  const review = state === "review";
  const failed = state === "failed";
  const verificationBlocked = state === "verification-error";
  const Icon = paid ? CheckCircle2 : review || failed ? AlertTriangle : Clock3;
  const title = paid ? "Payment confirmed" : review ? "Ask for help" : failed ? "Payment was not completed" : verificationBlocked ? "Payment confirmation needs attention" : state === "checking" ? "Checking payment" : "Confirming your payment";
  const message = paid
    ? "Your payment was confirmed. Continue to the order-status screen to follow the preparation and dispensing updates, and keep your order number available in case staff need to help."
    : review
      ? "Your payment needs a staff review before the order can continue. Show the order number below to the location staff so they can find the transaction and assist you."
      : state === "checking"
        ? "We are checking the latest response from the payment provider. Keep this page open for a moment, then continue to the order status when the result is available."
      : failed
        ? "Chapa reports that this transaction did not complete. If money was deducted, keep your order number and contact the company team before trying again."
        : verificationBlocked
          ? "The order service is still checking your payment. Do not pay again. The latest verification response is shown below while automatic checks continue."
        : "We have not received a final payment confirmation yet. This page is checking with Chapa and the order service automatically. Please wait here and do not start another payment.";

  return <div className="payment-result-page"><div className="payment-result-card">
    <span className={`result-icon ${paid ? "paid" : review ? "review" : "pending"}`}><Icon size={38}/></span>
    <h1>{title}</h1>
    <p aria-live="polite">{message}</p>
    {verificationBlocked && verificationError && <p className="payment-error" role="status">{verificationError}</p>}
    {orderId && <div className="result-reference"><small>ORDER</small><b>{orderId}</b></div>}
    {orderId && ["pending", "verification-error"].includes(state) && <button type="button" className="secondary-touch-button" onClick={() => { setState("checking"); setVerificationError(""); setRetryKey(value => value + 1); }}>CHECK PAYMENT AGAIN</button>}
  </div></div>;
}
