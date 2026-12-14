import { useEffect } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Info, Mail, MapPin, ShoppingBag, Store, Tag, Users, Wrench, Building2 } from "lucide-react";
import { useCart } from "./context/CartContext";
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
import MachineAdminDashboardPage from "./pages/MachineAdminDashboardPage";
import AboutPage from "./pages/AboutPage";
import ContactPage from "./pages/ContactPage";
import LocationsPage from "./pages/LocationsPage";
import MachineSalesPage from "./pages/MachineSalesPage";
import MachineSalesAdminPage from "./pages/MachineSalesAdminPage";
import SupportTicketsPage from "./pages/SupportTicketsPage";

const KIOSK_MODE = import.meta.env.VITE_KIOSK_MODE === "true";

function isKioskPath(pathname) {
  return ["/", "/shop", "/checkout", "/payment", "/payment/result"].includes(pathname)
    || pathname.startsWith("/order/");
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
  const { itemCount, machine } = useCart();
  const location = useLocation();
  const navigate = useNavigate();
  const isCustomerFlow = ["/shop", "/checkout"].includes(location.pathname);
  const kioskLocked = KIOSK_MODE && !isKioskPath(location.pathname);
  const activeOrder = readActiveOrder();
  const checkoutStarted = sessionStorage.getItem("smartvend-checkout-started") === "true";
  const transactionLock = Boolean(activeOrder?.orderId)
    || (checkoutStarted && itemCount > 0)
    || (location.pathname === "/checkout" && itemCount > 0)
    || location.pathname === "/payment"
    || location.pathname === "/payment/result"
    || location.pathname.startsWith("/order/");
  const transactionTarget = activeOrder?.checkoutUrl
    ? `/payment?orderId=${encodeURIComponent(activeOrder.orderId)}`
    : "/checkout";
  const transactionLocked = transactionLock && !isTransactionPath(location.pathname);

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
      <Link className="brand" to={transactionLock ? transactionTarget : "/"}><span className="brand-mark"><Store size={22}/></span><span>SMART<span className="brand-accent">VEND</span></span></Link>
      <div className="kiosk-header-right">
        {!KIOSK_MODE && !transactionLock && <nav className="public-info-nav" aria-label="SMARTVEND website menu">
          <Link to="/"><Store size={15}/> Home</Link>
          <Link to="/about"><Info size={15}/> About</Link>
          <Link to="/machines"><Tag size={15}/> Machines</Link>
          <Link to="/locations"><MapPin size={15}/> Locations</Link>
          <Link to="/contact"><Mail size={15}/> Contact</Link>
          <span className="menu-divider" aria-hidden="true" />
          <Link to="/company"><Building2 size={15}/> Company</Link>
          <Link to="/owner"><Users size={15}/> Machine owner</Link>
          <Link to="/machine-admin"><Wrench size={15}/> Machine admin</Link>
        </nav>}
        {machine && <span className={`machine-status ${machine.status === "online" ? "online" : "offline"}`}><i/>{machine.status === "online" ? "Machine online" : "Machine unavailable"}</span>}
        {location.pathname === "/shop" && <button className="header-cart" onClick={() => { sessionStorage.setItem("smartvend-checkout-started", "true"); navigate("/checkout"); }}><ShoppingBag size={19}/><span>Cart</span><b>{itemCount}</b></button>}
        {location.pathname === "/shop" && !transactionLock && <button className="header-home" onClick={() => navigate("/")} aria-label="Back to welcome"><ArrowLeft size={20}/></button>}
      </div>
    </header>
    <main className="kiosk-main">{kioskLocked ? <Navigate to="/" replace /> : transactionLocked ? <Navigate to={transactionTarget} replace /> : <Routes>
      <Route path="/" element={<WelcomePage/>}/>
      <Route path="/shop" element={<StorePage/>}/>
      <Route path="/checkout" element={<CheckoutPage/>}/>
      <Route path="/payment" element={<PaymentPage/>}/>
      <Route path="/payment/result" element={<PaymentResultPage/>}/>
      <Route path="/owner/activate" element={<OwnerActivationPage/>}/>
      <Route path="/owner" element={<OwnerDashboardPage/>}/>
      <Route path="/company" element={<CompanyDashboardPage/>}/>
      <Route path="/company/machine-sales" element={<MachineSalesAdminPage/>}/>
      <Route path="/company/support" element={<SupportTicketsPage/>}/>
      <Route path="/machine-admin" element={<MachineAdminDashboardPage/>}/>
      <Route path="/about" element={<AboutPage/>}/>
      <Route path="/contact" element={<ContactPage/>}/>
      <Route path="/locations" element={<LocationsPage/>}/>
      <Route path="/machines" element={<MachineSalesPage/>}/>
      <Route path="/order/:orderId" element={<OrderProgressPage/>}/>
      <Route path="*" element={<NotFoundPage/>}/>
    </Routes>}</main>
    <footer className="kiosk-footer"><span>SMARTVEND · CASHLESS PICKUP</span><span>{machine?.machine_code || "Vending machine"} · Secure Chapa checkout</span></footer>
  </div>;
}
