import { ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

export default function AboutPage() {
  return <section className="public-info-page">
    <div className="public-info-hero">
      <div>
        <span className="public-info-kicker"><Sparkles size={15}/> SMARTVEND COMPANY</span>
        <h1>Convenience, <em>within reach.</em></h1>
        <p>SMARTVEND makes everyday refreshments easy to find, simple to pay for, and ready when you are.</p>
        <Link className="primary-touch-button public-info-cta" to="/shop">VISIT THE STORE <ArrowRight size={18}/></Link>
      </div>
      <div className="public-info-orbit" aria-hidden="true"><span>SMART</span><strong>VEND</strong></div>
    </div>
    <div className="public-info-grid">
      <article><ShieldCheck size={22}/><h2>Reliable pickup</h2><p>Our connected vending experience keeps product availability and secure checkout in one clear flow.</p></article>
      <article><Sparkles size={22}/><h2>Made for daily life</h2><p>From a quick drink to a small snack, SMARTVEND is designed around fast, frictionless service.</p></article>
    </div>
  </section>;
}
