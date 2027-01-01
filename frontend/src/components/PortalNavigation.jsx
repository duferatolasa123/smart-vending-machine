import { NavLink } from "react-router-dom";
import { Boxes, Building2, ClipboardList, LifeBuoy, ShieldCheck, Tag, Users } from "lucide-react";

const COMPANY_LINKS = [
  { to: "/company", label: "Fleet overview", icon: Building2, end: true },
  { to: "/company/admins", label: "Team access", icon: Users },
  { to: "/company/machine-sales", label: "Machine sales", icon: Tag },
];

export function CompanyNavigation() {
  return <nav className="portal-role-navigation" aria-label="Company workspace navigation">
    <span className="portal-role-navigation-label">COMPANY WORKSPACE</span>
    <div className="portal-role-navigation-links">
      {COMPANY_LINKS.map(({ to, label, icon: Icon, end }) => <NavLink
        key={to}
        to={to}
        end={end}
        className={({ isActive }) => `portal-role-link ${isActive ? "is-active" : ""}`}
      >
        <Icon size={16} aria-hidden="true" />
        <span>{label}</span>
      </NavLink>)}
    </div>
  </nav>;
}

export function SectionNavigation({ label, items }) {
  return <nav className="portal-role-navigation portal-section-navigation" aria-label={`${label} sections`}>
    <span className="portal-role-navigation-label">{label}</span>
    <div className="portal-role-navigation-links">
      {items.map(({ href, to, end, label: itemLabel, icon: Icon }) => to
        ? <NavLink key={to} to={to} end={end} className={({ isActive }) => `portal-role-link ${isActive ? "is-active" : ""}`}>
          <Icon size={16} aria-hidden="true" />
          <span>{itemLabel}</span>
        </NavLink>
        : <a className="portal-role-link" href={href} key={href}>
          <Icon size={16} aria-hidden="true" />
          <span>{itemLabel}</span>
        </a>)}
    </div>
  </nav>;
}

export const OWNER_NAV_ITEMS = [
  { href: "#owner-machines", label: "My machines", icon: Building2 },
  { href: "#owner-pricing", label: "Pricing", icon: Tag },
  { href: "#owner-inventory", label: "Inventory", icon: Boxes },
  { href: "#owner-orders", label: "Orders", icon: ClipboardList },
  { to: "/owner/support", label: "Support", icon: LifeBuoy },
];

export const MACHINE_ADMIN_NAV_ITEMS = [
  { href: "#admin-assignments", label: "Assignments", icon: Building2 },
  { href: "#admin-permissions", label: "Permissions", icon: ShieldCheck },
  { href: "#admin-catalog", label: "Product catalog", icon: Tag },
];
