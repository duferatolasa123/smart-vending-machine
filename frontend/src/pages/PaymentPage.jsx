import { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, LoaderCircle, ShieldCheck } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { apiRequest } from "../services/api";

function getSavedOrder() {
  try { return JSON.parse(sessionStorage.getItem("smartvend-active-order") || "null"); }
  catch { return null; }
}

const PAID_ORDER_STATUSES = new Set(["PAID", "COMPLETED", "PAYMENT_REVIEW", "REFUND_PENDING", "REFUNDED"]);

function savePaidOrder(orderId, status) {
  let saved = {};
  try { saved = JSON.parse(sessionStorage.getItem("smartvend-active-order") || "{}"); }
  catch { saved = {}; }
  sessionStorage.setItem("smartvend-active-order", JSON.stringify({
    ...(saved?.orderId === orderId ? saved : {}),
    orderId,
    status,
  }));
  sessionStorage.setItem("smartvend-checkout-started", "true");
}

export default function PaymentPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const orderId = searchParams.get("orderId");
  const [order] = useState(getSavedOrder);
  const [orderStatus, setOrderStatus] = useState(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  const loadOrderStatus = useCallback(async () => {
    if (!orderId) return;
    const result = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/status`);
    setOrderStatus(result);
    if (PAID_ORDER_STATUSES.has(String(result.order_status || "").toUpperCase())) {
      savePaidOrder(orderId, result.order_status);
      navigate(`/order/${encodeURIComponent(orderId)}`, { replace: true });
    }
  }, [orderId, navigate]);

  useEffect(() => {
    if (!orderId || !order?.checkoutUrl || order.orderId !== orderId) {
      navigate("/", { replace: true });
      return undefined;
    }
    let active = true;
    let timeoutId;
    const poll = async () => {
      try {
        const result = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/status`);
        if (!active) return;
        setOrderStatus(result);
        setError("");
        if (PAID_ORDER_STATUSES.has(String(result.order_status || "").toUpperCase())) {
          savePaidOrder(orderId, result.order_status);
          navigate(`/order/${encodeURIComponent(orderId)}`, { replace: true });
          return;
        }
      } catch (requestError) {
        if (active) setError(requestError.message);
      }
      if (active) timeoutId = window.setTimeout(poll, 3500);
    };
    poll();
    return () => { active = false; window.clearTimeout(timeoutId); };
  }, [orderId, order, navigate]);

  async function verifyNow() {
    if (checking) return;
    setChecking(true);
    setError("");
    try {
      const result = await apiRequest("/api/payments/chapa/verify", {
        method: "POST",
        body: JSON.stringify({ order_id: orderId }),
      });
      if (result.owner_activation_token) {
        navigate(`/owner/activate?token=${encodeURIComponent(result.owner_activation_token)}`, { replace: true });
        return;
      }
      await loadOrderStatus();
    } catch (requestError) {
      setError(requestError.message || "Could not check the payment yet.");
    } finally {
      setChecking(false);
    }
  }

  const needsReview = orderStatus?.order_status === "PAYMENT_REVIEW";

  return <section className="payment-kiosk-screen payment-minimal">
    <div className="payment-step-heading">
      <h1>Complete your payment</h1>
      <p className="payment-intro">Scan this Chapa QR code with your supported payment app and follow the instructions on your device. Keep this screen open while the order status is checked; if the payment needs review, ask the location staff for assistance.</p>
      <strong>{order.currency || "ETB"} {Number(order.total).toFixed(0)}</strong>
      <span>Order {order.orderNumber}</span>
    </div>
    <div className="payment-scan-layout">
      <div className="qr-frame">
        {needsReview
          ? <div className="qr-state-icon review"><AlertTriangle size={48}/></div>
          : <QRCodeSVG value={order.checkoutUrl} size={270} level="H" includeMargin bgColor="#ffffff" fgColor="#17372b" aria-label="Chapa payment QR code"/>}
      </div>
      <div className="payment-instructions">
        <div className={`payment-wait-state ${needsReview ? "review" : ""}`} aria-live="polite">
          {needsReview ? <AlertTriangle size={20}/> : <LoaderCircle size={20} className="spin"/>}
          <span>{needsReview ? "Ask staff for help" : "Waiting for payment"}</span>
        </div>
        {error && <p className="payment-error" role="status">{error}</p>}
        <button className="check-payment-button" onClick={verifyNow} disabled={checking || needsReview}>
          {checking ? "CHECKING..." : "CHECK PAYMENT"}<ShieldCheck size={18}/>
        </button>
      </div>
    </div>
  </section>;
}
