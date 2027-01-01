import { ArrowRight, Check, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";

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
  showCreateAccount = false,
  isRegistering = false,
  onToggleMode,
  fullName = "",
  setFullName,
  minimal = false,
}) {
  return <section className={`page portal-page portal-login-page portal-tone-${tone} ${minimal ? "is-compact" : ""}`}>
    <div className={`portal-login-shell ${minimal ? "is-compact" : ""}`}>
      {!minimal && <div className="portal-login-story">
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
      </div>}

      <div className="portal-login-card">
        {!minimal && <div className="portal-login-card-heading">
          <span className="portal-login-lock"><LockKeyhole size={20} /></span>
          <span className="portal-card-kicker">{isRegistering ? "CREATE COMPANY ACCOUNT" : "SECURE SIGN-IN"}</span>
          <h2>{isRegistering ? "Start your workspace" : "Welcome back"}</h2>
          <p>{isRegistering ? "Create a company account to set up your operations workspace, review the machines in your fleet, and coordinate the team access you manage." : "Enter the email and password assigned to this role. After sign-in, the workspace shows the machines and management tools available to your account."}</p>
        </div>}
        <form className="portal-login-form" onSubmit={onSubmit}>
          {isRegistering && <><label htmlFor={`portal-name-${tone}`}>Full name</label><div className="portal-login-input"><UserRound size={17} aria-hidden="true" /><input id={`portal-name-${tone}`} type="text" autoComplete="name" placeholder="Your name" value={fullName} onChange={event => setFullName(event.target.value)} required minLength="2" maxLength="150" /></div></>}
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
            <span>{busy ? (isRegistering ? "CREATING ACCOUNT..." : "SIGNING IN...") : isRegistering ? "CREATE COMPANY ACCOUNT" : "SIGN IN TO WORKSPACE"}</span>
            <ArrowRight size={18} />
          </button>
        </form>
        {showCreateAccount && <button type="button" className="portal-mode-toggle" onClick={onToggleMode}>{isRegistering ? "Already have an account? Sign in" : "New company? Create an account"}</button>}
        {!minimal && <div className="portal-login-footnote"><ShieldCheck size={15} /><span>Your access is limited to the role and machines assigned to your account.</span></div>}
      </div>
    </div>
  </section>;
}
