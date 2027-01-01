import { ArrowLeft, Mail, MessageCircle, Phone } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";

export default function ContactPage() {
  const [searchParams] = useSearchParams();
  const machineName = searchParams.get("machine")?.trim();
  const subject = encodeURIComponent(machineName ? `SMARTVEND machine enquiry: ${machineName}` : "SMARTVEND enquiry");
  return <section className="public-info-page public-info-narrow">
    <Link className="public-info-back" to="/"><ArrowLeft size={16}/> Back to home</Link>
    <span className="public-info-kicker"><MessageCircle size={15}/> GET IN TOUCH</span>
    <h1>We are here to <em>help.</em></h1>
    <p className="public-info-lead">{machineName ? <>You are asking about <strong>{machineName}</strong>. Tell us about your business or location, the products you want to offer, and any capacity needs. Our team can confirm the current quotation and discuss delivery, installation, and setup.</> : "Reach out when you are comparing machine models, planning a location, or need help understanding a setup or quotation. Customers can also contact the team about a product, payment, or order issue. Include the machine name or order number when you have it so your question can be routed with the right context."}</p>
    <div className="contact-card"><Mail size={24}/><div><span>Email the company team</span><p>Use either address for machine sales, setup questions, or general assistance.</p><a href={`mailto:duferatolasa21@gmail.com?subject=${subject}`}>duferatolasa21@gmail.com</a><a href={`mailto:duferatolasa3@gmail.com?subject=${subject}`}>duferatolasa3@gmail.com</a></div></div>
    <div className="contact-card contact-phone-card"><Phone size={24}/><div><span>Call the company team</span><p>Choose a listed number for a direct conversation about your request.</p><a href="tel:0951799338">0951799338</a><a href="tel:0945722201">0945722201</a><a href="tel:0717920197">0717920197</a></div></div>
  </section>;
}
