import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { LockKeyhole, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";
import { setAdminToken } from "../auth/adminSession";

export default function OwnerActivationPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [complete, setComplete] = useState(false);

  async function activate(event) {
    event.preventDefault();
    if (password.length < 12) {
      setError("Use a password with at least 12 characters.");
      return;
    }
    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }
    setError("");
    try {
      const result = await apiRequest("/api/admin/auth/activate-owner", {
        method: "POST",
        body: JSON.stringify({
          activation_token: searchParams.get("token") || "",
          new_password: password,
        }),
      });
      setAdminToken(result.access_token);
      setComplete(true);
    } catch (requestError) {
      setError(requestError.message || "Activation failed.");
    }
  }

  return <section className="page payment-minimal">
    <div className="payment-step-heading">
      <h1>{complete ? "Account ready" : "Activate your owner account"}</h1>
      <span>{complete ? "Your machine ownership account is active. You can now sign in to the owner workspace to review the machine assigned to you and manage the tools available for that machine." : "Choose a password of at least 12 characters and enter it again to confirm. Once activation succeeds, use your owner account to access the assigned machine workspace."}</span>
    </div>
    {complete
      ? <button className="primary-touch-button" onClick={() => navigate("/owner", { replace: true })}>OPEN OWNER WORKSPACE <ShieldCheck size={20}/></button>
      : <form className="customer-details" onSubmit={activate}>
        <label><LockKeyhole size={16}/> New password<input type="password" minLength="12" value={password} onChange={event => setPassword(event.target.value)} required /></label>
        <label><LockKeyhole size={16}/> Confirm password<input type="password" minLength="12" value={confirmation} onChange={event => setConfirmation(event.target.value)} required /></label>
        {error && <p className="payment-error" role="alert">{error}</p>}
        <button className="primary-touch-button" type="submit">ACTIVATE ACCOUNT <ShieldCheck size={20}/></button>
      </form>}
  </section>;
}
