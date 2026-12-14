import { ArrowLeft, MapPin, Store } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../services/api";

export default function LocationsPage() {
  const [machines, setMachines] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/api/machines/").then(setMachines).catch(() => setMachines([])).finally(() => setLoading(false));
  }, []);

  return <section className="public-info-page public-info-narrow">
    <Link className="public-info-back" to="/"><ArrowLeft size={16}/> Back to store</Link>
    <span className="public-info-kicker"><MapPin size={15}/> FIND SMARTVEND</span>
    <h1>Find a machine <em>nearby.</em></h1>
    <p className="public-info-lead">Browse SMARTVEND machines currently operating at customer locations. To purchase a machine for your own business, visit our <Link to="/machines">machine collection</Link>.</p>
    <div className="location-list">
      {loading && <p className="public-info-muted">Loading locations...</p>}
      {!loading && !machines.length && <div className="location-empty"><Store size={25}/><h2>Locations are coming soon</h2><p>There are no active machines available to display right now.</p></div>}
      {machines.map(machine => <article className="location-card" key={machine.id}><span className="location-icon"><Store size={21}/></span><div><h2>{machine.name}</h2><p>{machine.location_description || "Location details coming soon."}</p><small><i className={machine.status === "online" ? "location-online" : ""}/>{machine.status === "online" ? "Available now" : "Currently unavailable"}</small></div><Link to="/shop">SHOP <ArrowLeft size={15} className="location-arrow"/></Link></article>)}
    </div>
  </section>;
}
