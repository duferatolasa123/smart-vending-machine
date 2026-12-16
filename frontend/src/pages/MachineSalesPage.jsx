import { ArrowRight, Check, Mail, Phone, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { machineCatalog } from "../data/machineCatalog";
import { apiRequest } from "../services/api";

const contacts = ["duferatolasa21@gmail.com", "duferatolasa3@gmail.com"];
const phoneNumbers = ["0951799338", "0945722201", "0717920197"];

function listingImage(model) {
  const fallback = machineCatalog.find(item => item.id === model.image_key || item.id === model.model_code?.toLowerCase())?.image || machineCatalog[0].image;
  const stored = typeof model.image_data === "string" ? model.image_data.trim() : "";
  if (!stored) return fallback;
  if (stored.startsWith("data:") || /^https?:\/\//i.test(stored) || stored.startsWith("/")) return stored;
  return `data:image/jpeg;base64,${stored}`;
}

export default function MachineSalesPage() {
  const [models, setModels] = useState(machineCatalog);

  useEffect(() => {
    apiRequest("/api/sales/machines").then(list => setModels(list.map(model => ({
      ...model,
      image: listingImage(model),
      price: Number(model.price) > 0 ? `${model.currency} ${Number(model.price).toLocaleString()}` : "Contact for price",
      details: Object.entries(model.specifications || {}).map(([key, value]) => `${key}: ${value}`),
    })))).catch(() => {});
  }, []);

  return <section className="machine-sales-page">
    <div className="machine-sales-hero">
      <div>
        <span className="public-info-kicker"><ShieldCheck size={15}/> SMARTVEND MACHINE SALES</span>
        <h1>Own the machine. <em>Grow the service.</em></h1>
        <p>Explore SMARTVEND vending machines for your business, location, or institution. Select a model, review the details, and contact our company for an exact quotation and delivery plan.</p>
        <div className="machine-sales-actions"><a className="primary-touch-button" href="#machine-models">VIEW MACHINE MODELS <ArrowRight size={18}/></a><Link className="secondary-touch-button" to="/about">ABOUT SMARTVEND</Link></div>
      </div>
      <div className="machine-sales-badge"><strong>SMART</strong><span>VENDING<br/>SYSTEMS</span></div>
    </div>
    <div id="machine-models" className="machine-models">
      <div className="machine-sales-heading"><div><span className="public-info-kicker">MACHINE COLLECTION</span><h2>Choose your <em>starting point.</em></h2></div><p>Every machine is quoted according to configuration, delivery, installation, and support requirements.</p></div>
      <div className="machine-model-grid">{models.map(model => <article className="machine-model-card" key={model.id}>
        <div className="machine-model-image"><img src={model.image} alt={`${model.name} vending machine`} onError={event => { event.currentTarget.src = machineCatalog[0].image; }}/></div>
        <div className="machine-model-content"><span className="machine-model-label">AVAILABLE MODEL</span><h3>{model.name}</h3><p>{model.description}</p><strong className="machine-model-price">{model.price}</strong><ul>{model.details.map(detail => <li key={detail}><Check size={15}/>{detail}</li>)}</ul><Link className="primary-touch-button machine-quote-button" to="/contact">REQUEST THIS MACHINE <ArrowRight size={17}/></Link></div>
      </article>)}</div>
    </div>
    <div className="machine-sales-contact"><div><span className="public-info-kicker">READY TO DISCUSS YOUR MACHINE?</span><h2>Talk to the SMARTVEND team.</h2><p>Ask about available models, customization, pricing, delivery, and installation.</p></div><div className="machine-contact-list">{contacts.map(contact => <a href={`mailto:${contact}`} key={contact}><Mail size={16}/>{contact}</a>)}{phoneNumbers.map(number => <a href={`tel:${number}`} key={number}><Phone size={16}/>{number}</a>)}</div></div>
  </section>;
}
