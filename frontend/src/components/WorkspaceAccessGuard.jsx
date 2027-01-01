import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { apiRequest } from "../services/api";
import {
  canAccessWorkspace,
  clearAdminToken,
  getAdminToken,
  normalizeRoleCodes,
  workspaceForRoles,
} from "../auth/adminSession";

export default function WorkspaceAccessGuard({ workspace, children }) {
  const location = useLocation();
  const navigate = useNavigate();
  const token = getAdminToken();
  const [state, setState] = useState(token ? "checking" : "signed-out");

  useEffect(() => {
    if (!token) {
      setState("signed-out");
      return undefined;
    }

    let active = true;
    apiRequest("/api/admin/auth/me", { token })
      .then(profile => {
        if (!active) return;
        const roles = normalizeRoleCodes(profile.roles);
        if (canAccessWorkspace(roles, workspace)) {
          setState("authorized");
          return;
        }

        const destination = workspaceForRoles(roles);
        if (destination) {
          const workspaceName = workspace === "owner" ? "owner" : "company";
          navigate(destination, {
            replace: true,
            state: {
              workspaceNotice: `This account is not permitted to enter the ${workspaceName} workspace. You were sent to the workspace assigned to your account.`,
            },
          });
          return;
        }

        clearAdminToken();
        navigate("/login", {
          replace: true,
          state: { workspace, loginMessage: "This account does not have company or owner workspace access." },
        });
      })
      .catch(() => {
        if (!active) return;
        clearAdminToken();
        navigate("/login", {
          replace: true,
          state: { workspace, loginMessage: "Your session expired. Please sign in again." },
        });
      });

    return () => { active = false; };
  }, [token, workspace, navigate]);

  if (!token) return <Navigate to="/login" replace state={{ workspace }} />;
  if (state === "authorized") return children;
  if (state === "checking") return <section className="page portal-page portal-dashboard"><p role="status">Checking workspace access…</p></section>;
  return <Navigate to="/login" replace state={{ workspace: location.state?.workspace || workspace }} />;
}
