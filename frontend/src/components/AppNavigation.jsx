import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";
import { NavLink, useLocation } from "react-router-dom";

const PUBLIC_LINKS = [
  { to: "/", label: "Home", end: true },
  { to: "/machines", label: "Machines" },
  { to: "/locations", label: "Locations" },
  { to: "/contact", label: "Contact" },
];

export default function AppNavigation({ hidden = false }) {
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => setMenuOpen(false), [location.pathname]);

  if (hidden) return null;

  return <div className={`site-navigation ${menuOpen ? "is-open" : ""}`}>
    <button
      type="button"
      className="site-menu-toggle"
      aria-label={menuOpen ? "Close navigation" : "Open navigation"}
      aria-expanded={menuOpen}
      aria-controls="site-navigation-panel"
      onClick={() => setMenuOpen(open => !open)}
    >
      {menuOpen ? <X size={19} /> : <Menu size={19} />}
    </button>
    <nav className="site-navigation-panel" id="site-navigation-panel" aria-label="Company navigation">
      {PUBLIC_LINKS.map(({ to, label, end }) => <NavLink
        key={to}
        to={to}
        end={end}
        className={({ isActive }) => `site-navigation-link ${isActive ? "is-active" : ""}`}
      >
        <span>{label}</span>
      </NavLink>)}
    </nav>
  </div>;
}
