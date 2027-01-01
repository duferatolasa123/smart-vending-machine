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

function ownerDescription(model, fallback) {
  const description = typeof model.description === "string" ? model.description.trim() : "";
  const internalLanguage = /raspberry|arduino|hardware|software|inventory tracking|remote monitoring|digital inventory|modular design|payment system|technical/i;
  if (description && !internalLanguage.test(description)) return description;
  if (model.image_key === fallback.id || model.model_code?.toLowerCase() === fallback.id) return fallback.description;
  return `${model.name || "This vending machine"} gives customers a convenient way to choose and purchase everyday products while helping owners serve more people in busy locations without adding a staffed sales counter.`;
}

export default function MachineSalesPage() {
  const [models, setModels] = useState(machineCatalog);

  useEffect(() => {
    apiRequest("/api/sales/machines").then(list => setModels(list.map(model => {
      const fallback = machineCatalog.find(item => item.id === model.image_key || item.id === model.model_code?.toLowerCase()) || machineCatalog[0];
      return {
        ...model,
        image: listingImage(model),
        description: ownerDescription(model, fallback),
        price: Number(model.price) > 0 ? `${model.currency} ${Number(model.price).toLocaleString()}` : "Contact for price",
        details: fallback.details,
      };
    }))).catch(() => {});
  }, []);

  return <section className="machine-sales-page">
    <div className="machine-sales-hero">
      <div>
        <span className="public-info-kicker"><ShieldCheck size={15}/> SMARTVEND MACHINE SALES</span>
        <h1>Own the machine. <em>Grow the service.</em></h1>
        <p>Explore vending machines for offices, campuses, shops, and other customer-facing locations. Each listing explains what the machine is suited for and how it can help an owner serve customers, then our team can confirm the model, final pricing, delivery, installation, and support for your site.</p>
        <div className="machine-sales-actions"><a className="primary-touch-button" href="#machine-models">VIEW MACHINE MODELS <ArrowRight size={18}/></a></div>
      </div>
      <div className="machine-sales-badge"><strong>SMART</strong><span>VENDING<br/>SYSTEMS</span></div>
    </div>
    <div id="machine-models" className="machine-models">
      <div className="machine-sales-heading"><div><span className="public-info-kicker">MACHINE COLLECTION</span><h2>Choose your <em>starting point.</em></h2></div><p>Compare the listed models, their intended locations, and the value they can provide for your business. The displayed price is a guide to the current listing; confirm the complete quotation with SMARTVEND because delivery, installation, and support needs can change the final plan.</p></div>
      <div className="machine-model-grid">{models.map(model => <article className="machine-model-card" key={model.id}>
        <div className="machine-model-image"><img src={model.image} alt={`${model.name} vending machine`} onError={event => { event.currentTarget.src = machineCatalog[0].image; }}/></div>
        <div className="machine-model-content"><span className="machine-model-label">AVAILABLE MODEL</span><h3>{model.name}</h3><p>{model.description}</p><strong className="machine-model-price">{model.price}</strong><ul>{model.details.map(detail => <li key={detail}><Check size={15}/>{detail}</li>)}</ul><Link className="primary-touch-button machine-quote-button" to="/contact">REQUEST THIS MACHINE <ArrowRight size={17}/></Link></div>
      </article>)}</div>
    </div>
    <div className="machine-sales-contact"><div><span className="public-info-kicker">READY TO DISCUSS YOUR MACHINE?</span><h2>Talk to the SMARTVEND team.</h2><p>Tell us about your location, the products you want to offer, and the way you expect to operate. We can help you review available models and discuss configuration, pricing, delivery, installation, and support before you decide on a machine.</p></div><div className="machine-contact-list">{contacts.map(contact => <a href={`mailto:${contact}`} key={contact}><Mail size={16}/>{contact}</a>)}{phoneNumbers.map(number => <a href={`tel:${number}`} key={number}><Phone size={16}/>{number}</a>)}</div></div>
  </section>;
}
