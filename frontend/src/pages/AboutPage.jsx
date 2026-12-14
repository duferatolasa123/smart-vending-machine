import { ArrowRight, Building2, ShieldCheck, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

export default function AboutPage() {
  return <section className="public-info-page">
    <div className="public-info-hero">
      <div>
        <span className="public-info-kicker"><Sparkles size={15}/> SMARTVEND COMPANY</span>
        <h1>Convenience, <em>within reach.</em></h1>
        <p>SMARTVEND helps businesses and institutions own, operate, and grow with modern cashless vending machines.</p>
        <Link className="primary-touch-button public-info-cta" to="/machines">EXPLORE OUR MACHINES <ArrowRight size={18}/></Link>
      </div>
      <div className="public-info-orbit" aria-hidden="true"><span>SMART</span><strong>VEND</strong></div>
    </div>
    <div className="public-info-grid">
      <article><Building2 size={22}/><h2>Machines for your business</h2><p>Choose a vending system for your location, then work with our team on configuration, delivery, and installation.</p></article>
      <article><ShieldCheck size={22}/><h2>Connected operation</h2><p>Our platform brings together cashless checkout, machine monitoring, inventory, and owner access.</p></article>
    </div>
  </section>;
}
