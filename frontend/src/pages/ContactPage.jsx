import { ArrowLeft, Mail, MessageCircle, Phone } from "lucide-react";
import { Link } from "react-router-dom";

export default function ContactPage() {
  return <section className="public-info-page public-info-narrow">
    <Link className="public-info-back" to="/"><ArrowLeft size={16}/> Back to store</Link>
    <span className="public-info-kicker"><MessageCircle size={15}/> GET IN TOUCH</span>
    <h1>We are here to <em>help.</em></h1>
    <p className="public-info-lead">Have a question about a machine, a product, or an order? Contact the SMARTVEND team and we will help you find the right next step.</p>
    <div className="contact-card"><Mail size={24}/><div><span>Company email</span><a href="mailto:duferatolasa21@gmail.com">duferatolasa21@gmail.com</a><a href="mailto:duferatolasa3@gmail.com">duferatolasa3@gmail.com</a></div></div>
    <div className="contact-card contact-phone-card"><Phone size={24}/><div><span>Company phone</span><a href="tel:0951799338">0951799338</a><a href="tel:0945722201">0945722201</a><a href="tel:0717920197">0717920197</a></div></div>
  </section>;
}
