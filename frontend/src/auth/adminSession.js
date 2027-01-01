export const ADMIN_TOKEN_KEY = "smartvend-company-token";
const LEGACY_OWNER_TOKEN_KEY = "smartvend-owner-token";

const COMPANY_WORKSPACE_ROLES = new Set([
  "SUPER_ADMIN",
  "ADMIN",
  "COMPANY_ADMIN",
  "COMPANY_VIEWER",
]);

export function getAdminToken() {
  const current = sessionStorage.getItem(ADMIN_TOKEN_KEY);
  if (current) return current;
  const legacyOwnerToken = sessionStorage.getItem(LEGACY_OWNER_TOKEN_KEY);
  if (legacyOwnerToken) {
    sessionStorage.setItem(ADMIN_TOKEN_KEY, legacyOwnerToken);
    sessionStorage.removeItem(LEGACY_OWNER_TOKEN_KEY);
  }
  return legacyOwnerToken || "";
}

export function setAdminToken(token) {
  sessionStorage.setItem(ADMIN_TOKEN_KEY, token);
  sessionStorage.removeItem(LEGACY_OWNER_TOKEN_KEY);
}

export function clearAdminToken() {
  sessionStorage.removeItem(ADMIN_TOKEN_KEY);
  sessionStorage.removeItem(LEGACY_OWNER_TOKEN_KEY);
}

export function normalizeRoleCodes(roles) {
  return new Set((Array.isArray(roles) ? roles : []).map(role => {
    if (typeof role === "string") return role.trim().toUpperCase();
    return String(role?.code || "").trim().toUpperCase();
  }).filter(Boolean));
}

export function canAccessWorkspace(roleCodes, workspace) {
  const roles = roleCodes instanceof Set ? roleCodes : normalizeRoleCodes(roleCodes);
  if (workspace === "company") {
    return [...COMPANY_WORKSPACE_ROLES].some(role => roles.has(role));
  }
  if (workspace === "owner") {
    return roles.has("MACHINE_OWNER")
      && ![...COMPANY_WORKSPACE_ROLES].some(role => roles.has(role));
  }
  return false;
}

export function workspaceForRoles(roleCodes, preferredWorkspace) {
  const roles = roleCodes instanceof Set ? roleCodes : normalizeRoleCodes(roleCodes);
  if (preferredWorkspace && canAccessWorkspace(roles, preferredWorkspace)) {
    return `/${preferredWorkspace}`;
  }
  if (canAccessWorkspace(roles, "company")) return "/company";
  if (canAccessWorkspace(roles, "owner")) return "/owner";
  return null;
}
