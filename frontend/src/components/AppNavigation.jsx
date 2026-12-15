import { useEffect, useState } from "react";
import { Building2, ChevronDown, Home, Info, MapPin, Menu, PackageSearch, Tag, Users, Wrench, X } from "lucide-react";
import { NavLink, useLocation } from "react-router-dom";

const PUBLIC_LINKS = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/shop", label: "Shop", icon: PackageSearch },
  { to: "/machines", label: "Machines", icon: Tag },
  { to: "/locations", label: "Locations", icon: MapPin },
  { to: "/about", label: "About", icon: Info },
];

const WORKSPACES = [
  { to: "/company", label: "Company operations", detail: "Fleet, sales & customer care", icon: Building2 },
  { to: "/owner", label: "Machine owner", detail: "Pricing, inventory & orders", icon: Users },
  { to: "/machine-admin", label: "Machine administrator", detail: "Assigned machines & tools", icon: Wrench },
];

export default function AppNavigation({ hidden = false }) {
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [workspaceOpen, setWorkspaceOpen] = useState(false);

  useEffect(() => {
    setMenuOpen(false);
    setWorkspaceOpen(false);
  }, [location.pathname]);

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
    <nav className="site-navigation-panel" id="site-navigation-panel" aria-label="Main navigation">
      <div className="site-navigation-links">
        {PUBLIC_LINKS.map(({ to, label, icon: Icon, end }) => <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) => `site-navigation-link ${isActive ? "is-active" : ""}`}
        >
          <Icon size={15} aria-hidden="true" />
          <span>{label}</span>
        </NavLink>)}
        <NavLink to="/contact" className={({ isActive }) => `site-navigation-link site-contact-link ${isActive ? "is-active" : ""}`}>
          Contact
        </NavLink>
      </div>
      <div className="site-workspace-picker">
        <button
          type="button"
          className={`site-workspace-trigger ${workspaceOpen ? "is-open" : ""}`}
          aria-expanded={workspaceOpen}
          aria-controls="workspace-menu"
          onClick={() => setWorkspaceOpen(open => !open)}
        >
          <span className="site-workspace-trigger-icon"><Building2 size={15} aria-hidden="true" /></span>
          <span>Workspaces</span>
          <ChevronDown size={14} aria-hidden="true" />
        </button>
        {workspaceOpen && <div className="site-workspace-menu" id="workspace-menu" aria-label="Choose a workspace">
          <span className="site-workspace-menu-label">ROLE-BASED ACCESS</span>
          {WORKSPACES.map(({ to, label, detail, icon: Icon }) => <NavLink className="site-workspace-option" to={to} key={to}>
            <span className="site-workspace-option-icon"><Icon size={16} aria-hidden="true" /></span>
            <span><strong>{label}</strong><small>{detail}</small></span>
          </NavLink>)}
        </div>}
      </div>
    </nav>
  </div>;
}
