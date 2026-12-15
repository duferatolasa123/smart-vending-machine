import { ArrowRight, Check, LockKeyhole, Mail, ShieldCheck } from "lucide-react";

export default function PortalSignIn({
  tone,
  eyebrow,
  title,
  highlight,
  description,
  email,
  setEmail,
  password,
  setPassword,
  error,
  busy,
  onSubmit,
  features,
}) {
  return <section className={`page portal-page portal-login-page portal-tone-${tone}`}>
    <div className="portal-login-shell">
      <div className="portal-login-story">
        <div className="portal-brand-lockup">
          <span className="portal-brand-mark"><ShieldCheck size={21} /></span>
          <span><b>SMARTVEND</b><small>OPERATIONS PORTAL</small></span>
        </div>
        <span className="portal-eyebrow">{eyebrow}</span>
        <h1>{title} <em>{highlight}</em></h1>
        <p className="portal-story-copy">{description}</p>
        <ul className="portal-feature-list">
          {features.map(feature => <li key={feature}><span><Check size={14} /></span>{feature}</li>)}
        </ul>
        <div className="portal-story-art" aria-hidden="true">
          <span className="portal-art-orbit portal-art-orbit-one" />
          <span className="portal-art-orbit portal-art-orbit-two" />
          <div className="portal-art-card">
            <span className="portal-art-shield"><ShieldCheck size={28} /></span>
            <span><b>Protected workspace</b><small>Role-based access</small></span>
            <i><Check size={13} /></i>
          </div>
          <span className="portal-art-glow" />
        </div>
      </div>

      <div className="portal-login-card">
        <div className="portal-login-card-heading">
          <span className="portal-login-lock"><LockKeyhole size={20} /></span>
          <span className="portal-card-kicker">SECURE SIGN-IN</span>
          <h2>Welcome back</h2>
          <p>Sign in with the account assigned to this workspace.</p>
        </div>
        <form className="portal-login-form" onSubmit={onSubmit}>
          <label htmlFor={`portal-email-${tone}`}>Email address</label>
          <div className="portal-login-input">
            <Mail size={17} aria-hidden="true" />
            <input
              id={`portal-email-${tone}`}
              type="email"
              autoComplete="username"
              placeholder="you@company.com"
              value={email}
              onChange={event => setEmail(event.target.value)}
              required
            />
          </div>
          <label htmlFor={`portal-password-${tone}`}>Password</label>
          <div className="portal-login-input">
            <LockKeyhole size={17} aria-hidden="true" />
            <input
              id={`portal-password-${tone}`}
              type="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={event => setPassword(event.target.value)}
              required
            />
          </div>
          {error && <p className="portal-login-error" role="alert">{error}</p>}
          <button className="portal-login-submit" type="submit" disabled={busy}>
            <span>{busy ? "SIGNING IN..." : "SIGN IN TO WORKSPACE"}</span>
            <ArrowRight size={18} />
          </button>
        </form>
        <div className="portal-login-footnote"><ShieldCheck size={15} /><span>Your access is limited to the role and machines assigned to your account.</span></div>
      </div>
    </div>
  </section>;
}
