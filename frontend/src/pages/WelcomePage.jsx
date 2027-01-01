import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { machineCatalog } from "../data/machineCatalog";
import { apiRequest } from "../services/api";

function toHomeMachine(model) {
  const fallback = machineCatalog.find(item => item.id === model.image_key || item.id === model.model_code?.toLowerCase()) || machineCatalog[0];
  const storedImage = typeof model.image_data === "string" ? model.image_data.trim() : "";
  const image = storedImage
    ? (storedImage.startsWith("data:") ? storedImage : `data:image/jpeg;base64,${storedImage}`)
    : fallback.image;
  return {
    ...fallback,
    ...model,
    image,
    description: ownerDescription(model, fallback),
    price: model.price != null ? `${model.currency || "ETB"} ${Number(model.price).toLocaleString()}` : fallback.price,
    details: fallback.details,
  };
}

function ownerDescription(model, fallback) {
  const description = typeof model.description === "string" ? model.description.trim() : "";
  const internalLanguage = /raspberry|arduino|hardware|software|inventory tracking|remote monitoring|digital inventory|modular design|payment system|technical/i;
  if (description && !internalLanguage.test(description)) return description;
  if (model.image_key === fallback.id || model.model_code?.toLowerCase() === fallback.id) return fallback.description;
  return `${model.name || "This vending machine"} gives customers a convenient way to choose and purchase everyday products while helping owners serve more people in busy locations without adding a staffed sales counter.`;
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

  return <section className="public-home-page">
    <header className="public-home-intro">
      <h1>Smart vending for <em>everyday places.</em></h1>
      <p className="public-home-lead">SMARTVEND helps businesses, schools, campuses, and other organizations offer convenient self-service shopping with vending machines suited to their space and customers. Browse the models below, then contact our team with the machine you are interested in and a little about your location. We can discuss product capacity, final pricing, delivery, installation, and the setup that fits your needs.</p>
    </header>

    <section id="machines" className="public-home-machines" aria-labelledby="public-machines-title">
      <div className="public-home-section-heading">
        <div>
          <h2 id="public-machines-title">Available vending machines</h2>
          <p>Compare the current models and contact us for a quotation for your location.</p>
        </div>
      </div>
      <div className="public-home-machine-list">
        {models.map(model => <article className="public-home-machine" key={model.id || model.model_code}>
          <div className="public-home-machine-image"><img src={model.image} alt={`${model.name} vending machine`} /></div>
          <div className="public-home-machine-content">
            <div className="public-home-machine-meta"><strong>{model.price}</strong></div>
            <h3>{model.name}</h3>
            <p>{model.description}</p>
            <Link className="public-home-detail-link" to={`/contact?machine=${encodeURIComponent(model.name)}`}>Ask our team about this machine</Link>
          </div>
        </article>)}
      </div>
    </section>

  </section>;
}
