import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import PortalSignIn from "../components/PortalSignIn";
import { apiRequest } from "../services/api";
import {
  clearAdminToken,
  getAdminToken,
  normalizeRoleCodes,
  setAdminToken,
  workspaceForRoles,
} from "../auth/adminSession";

export default function AdminLoginPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const requestedWorkspace = location.state?.workspace;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [isRegistering, setIsRegistering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const existingToken = getAdminToken();
    if (!existingToken) return undefined;
    let active = true;
    apiRequest("/api/admin/auth/me", { token: existingToken })
      .then(profile => {
        if (!active) return;
        const destination = workspaceForRoles(profile.roles, requestedWorkspace);
        if (destination) navigate(destination, { replace: true });
        else {
          clearAdminToken();
          setError("This account does not have company or owner workspace access.");
        }
      })
      .catch(() => { clearAdminToken(); });
    return () => { active = false; };
  }, [navigate, requestedWorkspace]);

  async function continueToWorkspace(token) {
    setAdminToken(token);
    const profile = await apiRequest("/api/admin/auth/me", { token });
    const roles = normalizeRoleCodes(profile.roles);
    const destination = workspaceForRoles(roles, requestedWorkspace);
    if (!destination) {
      clearAdminToken();
      throw new Error("This account is not assigned to the company or owner workspace.");
    }
    const requestedRoute = requestedWorkspace ? `/${requestedWorkspace}` : null;
    const state = requestedRoute && destination !== requestedRoute
      ? { workspaceNotice: `Your account cannot enter ${requestedWorkspace} access. Opening the workspace assigned to your account.` }
      : undefined;
    navigate(destination, { replace: true, state });
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest(
        isRegistering ? "/api/admin/auth/register-company" : "/api/admin/auth/login",
        {
          method: "POST",
          body: JSON.stringify(isRegistering ? { full_name: fullName, email, password } : { email, password }),
        },
      );
      await continueToWorkspace(result.access_token);
    } catch (requestError) {
      clearAdminToken();
      setError(requestError.message || (isRegistering ? "Could not create the account." : "Login failed."));
    } finally {
      setBusy(false);
    }
  }

  return <PortalSignIn
    tone="company"
    eyebrow="SMARTVEND ACCESS"
    title="Sign in to your"
    highlight="workspace."
    description=""
    email={email}
    setEmail={setEmail}
    password={password}
    setPassword={setPassword}
    error={error || location.state?.loginMessage || ""}
    busy={busy}
    onSubmit={submit}
    features={[]}
    showCreateAccount
    isRegistering={isRegistering}
    onToggleMode={() => { setIsRegistering(value => !value); setError(""); }}
    fullName={fullName}
    setFullName={setFullName}
    minimal
  />;
}
