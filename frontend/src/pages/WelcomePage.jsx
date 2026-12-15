import { useEffect, useState } from "react";
import { Activity, ArrowRight, ArrowUpRight, Building2, Check, CreditCard, MapPin, ShieldCheck, Wrench } from "lucide-react";
import { Link } from "react-router-dom";
import { machineCatalog } from "../data/machineCatalog";
import { apiRequest } from "../services/api";

function toHomeMachine(model) {
  const fallback = machineCatalog.find(item => item.id === model.image_key || item.id === model.model_code?.toLowerCase()) || machineCatalog[0];
  const specifications = Object.entries(model.specifications || {}).map(([key, value]) => `${key}: ${value}`);
  return {
    ...fallback,
    ...model,
    image: fallback.image,
    price: model.price != null ? `${model.currency || "ETB"} ${Number(model.price).toLocaleString()}` : fallback.price,
    details: specifications.length ? specifications : fallback.details,
  };
}

export default function WelcomePage() {
  const [models, setModels] = useState(machineCatalog);

  useEffect(() => {
    let active = true;
    apiRequest("/api/sales/machines")
      .then(list => {
        if (active && Array.isArray(list) && list.length) setModels(list.map(toHomeMachine));
      })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  return <section className="company-home-page">
    <div className="company-home-hero">
      <div className="company-home-copy">
        <span className="company-home-eyebrow"><span /> INTELLIGENT VENDING · BUILT FOR BUSINESS</span>
        <h1>Smarter retail.<br /><em>Simply delivered.</em></h1>
        <p>SMARTVEND brings modern cashless vending, connected machine operations, and practical ownership tools together in one reliable platform.</p>
        <div className="company-home-actions">
          <Link className="company-home-primary" to="/machines">Explore our machines <ArrowRight size={17} /></Link>
          <Link className="company-home-secondary" to="/about">Discover SMARTVEND <ArrowUpRight size={15} /></Link>
        </div>
        <div className="company-home-assurance"><ShieldCheck size={16} /><span>Designed for operators, businesses, and the people they serve.</span></div>
      </div>
      <div className="company-home-visual" aria-label="SMARTVEND machine showcase">
        <div className="company-home-visual-glow" />
        <div className="company-home-visual-frame"><img src={machineCatalog[0].image} alt="SMARTVEND Compact vending machine" /></div>
        <div className="company-home-float-card company-home-float-top"><span><CreditCard size={16} /></span><div><strong>Cashless ready</strong><small>A smooth customer checkout</small></div><i /></div>
        <div className="company-home-float-card company-home-float-bottom"><span><Activity size={16} /></span><div><strong>Connected operations</strong><small>Stay closer to your fleet</small></div></div>
        <span className="company-home-visual-caption">SMARTVEND · CONNECTED COMMERCE</span>
      </div>
    </div>

    <div className="company-home-capabilities" aria-label="SMARTVEND platform capabilities">
      <div><CreditCard size={18} /><span><strong>Cashless by design</strong><small>Simple, secure digital checkout</small></span></div>
      <div><Activity size={18} /><span><strong>Operational visibility</strong><small>Useful machine and sales signals</small></span></div>
      <div><Building2 size={18} /><span><strong>Owner-ready tools</strong><small>Pricing, stock, and order workflows</small></span></div>
    </div>

    <section className="company-home-machines" aria-labelledby="company-machines-title">
      <div className="company-home-section-heading">
        <div><span className="company-home-section-kicker">OUR MACHINE COLLECTION</span><h2 id="company-machines-title">The right fit for <em>your location.</em></h2></div>
        <Link className="company-home-text-link" to="/machines">View all machines <ArrowRight size={16} /></Link>
      </div>
      <div className="company-home-machine-grid">
        {models.map(model => <article className="company-home-machine-card" key={model.id || model.model_code}>
          <div className="company-home-machine-image"><img src={model.image} alt={`${model.name} vending machine`} /><span>SMARTVEND SYSTEMS</span></div>
          <div className="company-home-machine-body">
            <div className="company-home-machine-topline"><span>VENDING SOLUTION</span><b>{model.price}</b></div>
            <h3>{model.name}</h3>
            <p>{model.description}</p>
            <ul>{(model.details || []).slice(0, 3).map((detail, index) => <li key={`${model.id || model.model_code}-${index}`}><Check size={14} />{detail}</li>)}</ul>
            <Link to="/machines" className="company-home-card-link">View model details <ArrowRight size={15} /></Link>
          </div>
        </article>)}
      </div>
    </section>

    <section className="company-home-platform" aria-labelledby="company-platform-title">
      <div className="company-home-platform-intro"><span className="company-home-section-kicker">MORE THAN A MACHINE</span><h2 id="company-platform-title">A connected way to <em>operate.</em></h2><p>From the first location conversation to everyday stock and service work, SMARTVEND helps bring the moving parts of vending into one clear operating experience.</p><Link to="/about" className="company-home-text-link">How SMARTVEND works <ArrowRight size={16} /></Link></div>
      <div className="company-home-service-grid">
        <article><span><MapPin size={19} /></span><small>01 · PLAN</small><h3>Built around your location</h3><p>Discuss the right machine format, product mix, placement, and operating needs for your business or institution.</p></article>
        <article><span><Wrench size={19} /></span><small>02 · LAUNCH</small><h3>Set up with confidence</h3><p>Bring machine configuration, cashless checkout, and practical operating workflows together for launch.</p></article>
        <article><span><Activity size={19} /></span><small>03 · OPERATE</small><h3>Keep the work moving</h3><p>Use owner and operations tools to keep an eye on stock, machine activity, and customer support.</p></article>
      </div>
    </section>

    <section className="company-home-contact">
      <div><span className="company-home-section-kicker">LET’S BUILD A BETTER VENDING EXPERIENCE</span><h2>Have a location in mind?</h2><p>Talk with our team about machine options, setup, delivery, and support.</p></div>
      <Link className="company-home-primary" to="/contact">Talk to our team <ArrowRight size={17} /></Link>
    </section>
  </section>;
}
