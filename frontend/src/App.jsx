import { useEffect } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ShoppingBag, X } from "lucide-react";
import { useCart } from "./context/CartContext";
import AppNavigation from "./components/AppNavigation";
import WelcomePage from "./pages/WelcomePage";
import StorePage from "./pages/StorePage";
import CheckoutPage from "./pages/CheckoutPage";
import PaymentPage from "./pages/PaymentPage";
import PaymentResultPage from "./pages/PaymentResultPage";
import OrderProgressPage from "./pages/OrderProgressPage";
import NotFoundPage from "./pages/NotFoundPage";
import OwnerActivationPage from "./pages/OwnerActivationPage";
import OwnerDashboardPage from "./pages/OwnerDashboardPage";
import CompanyDashboardPage from "./pages/CompanyDashboardPage";
import CompanyAdminManagementPage from "./pages/CompanyAdminManagementPage";
import MachineAdminDashboardPage from "./pages/MachineAdminDashboardPage";
import ContactPage from "./pages/ContactPage";
import LocationsPage from "./pages/LocationsPage";
import MachineSalesPage from "./pages/MachineSalesPage";
import MachineSalesAdminPage from "./pages/MachineSalesAdminPage";
import SupportTicketsPage from "./pages/SupportTicketsPage";
import AdminLoginPage from "./pages/AdminLoginPage";
import WorkspaceAccessGuard from "./components/WorkspaceAccessGuard";

const KIOSK_MODE = import.meta.env.VITE_KIOSK_MODE === "true";

function isKioskPath(pathname) {
  return ["/shop", "/checkout", "/payment", "/payment/result"].includes(pathname)
    || pathname.startsWith("/order/");
}

function isCustomerExperience(pathname) {
  return ["/shop", "/checkout", "/payment", "/payment/result"].includes(pathname)
    || pathname.startsWith("/order/");
}

function isWorkspacePage(pathname) {
  return pathname === "/owner"
    || pathname === "/machine-admin"
    || pathname === "/login"
    || pathname.startsWith("/company");
}

function readActiveOrder() {
  try {
    return JSON.parse(sessionStorage.getItem("smartvend-active-order") || "null");
  } catch {
    return null;
  }
}

function isTransactionPath(pathname) {
  return ["/checkout", "/payment", "/payment/result"].includes(pathname)
    || pathname.startsWith("/order/");
}

export default function App() {
  const { itemCount, machine, clearCart } = useCart();
  const location = useLocation();
  const navigate = useNavigate();
  const isCustomerFlow = ["/shop", "/checkout"].includes(location.pathname);
  const kioskLocked = KIOSK_MODE && !isKioskPath(location.pathname);
  const activeOrder = readActiveOrder();
  const activeOrderStatus = String(activeOrder?.status || "").toUpperCase();
  const paidOrderActive = ["PAID", "COMPLETED", "PAYMENT_REVIEW", "REFUND_PENDING", "REFUNDED"].includes(activeOrderStatus);
  const checkoutStarted = sessionStorage.getItem("smartvend-checkout-started") === "true";
  const transactionLock = Boolean(activeOrder?.orderId)
    || (checkoutStarted && itemCount > 0)
    || (location.pathname === "/checkout" && itemCount > 0)
    || location.pathname === "/payment"
    || location.pathname === "/payment/result"
    || location.pathname.startsWith("/order/");
  const transactionTarget = activeOrder?.orderId && paidOrderActive
    ? `/order/${encodeURIComponent(activeOrder.orderId)}`
    : activeOrder?.orderId && activeOrderStatus === "VERIFYING"
      ? `/payment/result?order_id=${encodeURIComponent(activeOrder.orderId)}`
      : activeOrder?.checkoutUrl
        ? `/payment?orderId=${encodeURIComponent(activeOrder.orderId)}`
        : "/checkout";
  const transactionLocked = transactionLock && !isTransactionPath(location.pathname);
  const customerExperience = isCustomerExperience(location.pathname);
  const workspacePage = isWorkspacePage(location.pathname);
  const isolatedPage = KIOSK_MODE || customerExperience || workspacePage || location.pathname === "/owner/activate";

  function cancelPurchase() {
    if (paidOrderActive || location.pathname === "/payment/result" || location.pathname.startsWith("/order/")) {
      return;
    }
    const hasActiveOrder = Boolean(readActiveOrder()?.orderId)
      || sessionStorage.getItem("smartvend-checkout-busy") === "true";
    if (hasActiveOrder && !window.confirm("A payment or machine order may already be in progress and cannot be cancelled here. Return to product selection anyway?")) {
      return;
    }
    clearCart();
    sessionStorage.removeItem("smartvend-active-order");
    sessionStorage.removeItem("smartvend-checkout-started");
    sessionStorage.removeItem("smartvend-checkout-busy");
    navigate("/shop", { replace: true });
  }

  useEffect(() => {
    if (!isCustomerFlow) return undefined;
    let timeoutId;
    const reset = () => {
      window.clearTimeout(timeoutId);
      timeoutId = window.setTimeout(() => {
        if (sessionStorage.getItem("smartvend-checkout-busy") === "true") {
          reset();
          return;
        }
        navigate("/");
      }, 90000);
    };
    ["pointerdown", "touchstart", "keydown"].forEach(eventName =>
      window.addEventListener(eventName, reset, { passive: true })
    );
    reset();
    return () => {
      window.clearTimeout(timeoutId);
      ["pointerdown", "touchstart", "keydown"].forEach(eventName =>
        window.removeEventListener(eventName, reset)
      );
    };
  }, [isCustomerFlow, navigate]);

  return <div className="app-shell kiosk-shell">
    <header className="kiosk-topbar">
      {isolatedPage
        ? <div className="brand" aria-label="SMARTVEND"><span>SMART<span className="brand-accent">VEND</span></span></div>
        : <Link className="brand" to="/"><span>SMART<span className="brand-accent">VEND</span></span></Link>}
      <div className="kiosk-header-right">
        <AppNavigation hidden={isolatedPage || transactionLock} />
        {customerExperience && machine && <span className={`machine-status ${machine.status === "online" ? "online" : "offline"}`}><i/>{machine.status === "online" ? "Machine online" : "Machine unavailable"}</span>}
        {location.pathname === "/shop" && <button className="header-cart" onClick={() => { sessionStorage.setItem("smartvend-checkout-started", "true"); navigate("/checkout"); }}><ShoppingBag size={19}/><span>Cart</span><b>{itemCount}</b></button>}
        {customerExperience && !paidOrderActive && location.pathname !== "/payment/result" && !location.pathname.startsWith("/order/") && <button className="cancel-flow-button" type="button" onClick={cancelPurchase} aria-label="Cancel purchase and return to product selection"><X size={17}/><span>Cancel</span></button>}
      </div>
    </header>
    <main className="kiosk-main">{kioskLocked ? <Navigate to="/shop" replace /> : transactionLocked ? <Navigate to={transactionTarget} replace /> : <Routes>
      <Route path="/" element={KIOSK_MODE ? <Navigate to="/shop" replace /> : <WelcomePage/>}/>
      <Route path="/shop" element={<StorePage/>}/>
      <Route path="/checkout" element={<CheckoutPage/>}/>
      <Route path="/payment" element={<PaymentPage/>}/>
      <Route path="/payment/result" element={<PaymentResultPage/>}/>
      <Route path="/login" element={<AdminLoginPage/>}/>
      <Route path="/owner/activate" element={<OwnerActivationPage/>}/>
      <Route path="/owner" element={<WorkspaceAccessGuard workspace="owner"><OwnerDashboardPage/></WorkspaceAccessGuard>}/>
      <Route path="/owner/support" element={<WorkspaceAccessGuard workspace="owner"><SupportTicketsPage workspace="owner"/></WorkspaceAccessGuard>}/>
      <Route path="/company" element={<WorkspaceAccessGuard workspace="company"><CompanyDashboardPage/></WorkspaceAccessGuard>}/>
      <Route path="/company/admins" element={<WorkspaceAccessGuard workspace="company"><CompanyAdminManagementPage/></WorkspaceAccessGuard>}/>
      <Route path="/company/machine-sales" element={<WorkspaceAccessGuard workspace="company"><MachineSalesAdminPage/></WorkspaceAccessGuard>}/>
      <Route path="/company/support" element={<Navigate to="/company" replace />}/>
      <Route path="/machine-admin" element={<MachineAdminDashboardPage/>}/>
      <Route path="/contact" element={<ContactPage/>}/>
      <Route path="/locations" element={<LocationsPage/>}/>
      <Route path="/machines" element={<MachineSalesPage/>}/>
      <Route path="/order/:orderId" element={<OrderProgressPage/>}/>
      <Route path="*" element={<NotFoundPage/>}/>
    </Routes>}</main>
    {!isolatedPage && <footer className="company-site-footer"><span>SMARTVEND</span><div><Link to="/machines">Machines</Link><Link to="/locations">Locations</Link><Link to="/contact">Contact</Link></div></footer>}
  </div>;
}
