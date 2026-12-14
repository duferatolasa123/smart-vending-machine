import { ArrowLeft, Mail, MessageCircle } from "lucide-react";
import { Link } from "react-router-dom";

export default function ContactPage() {
  return <section className="public-info-page public-info-narrow">
    <Link className="public-info-back" to="/"><ArrowLeft size={16}/> Back to store</Link>
    <span className="public-info-kicker"><MessageCircle size={15}/> GET IN TOUCH</span>
    <h1>We are here to <em>help.</em></h1>
    <p className="public-info-lead">Have a question about a machine, a product, or an order? Contact the SMARTVEND team and we will help you find the right next step.</p>
    <div className="contact-card">
      <Mail size={24}/>
      <div><span>Email support</span><a href="mailto:support@smartvend.example">support@smartvend.example</a><small>Replace this address with your company support email before launch.</small></div>
    </div>
  </section>;
}
