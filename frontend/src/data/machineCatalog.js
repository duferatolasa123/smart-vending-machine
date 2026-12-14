import proMachineImage from "../assets/machines/smartvend-pro.svg";
import firstMachinePhoto from "../assets/machines/machine1.jpg";

// The backend sale-listing API can replace this fallback catalog after deployment.
export const machineCatalog = [
  {
    id: "smartvend-compact",
    name: "SMARTVEND Compact",
    image: firstMachinePhoto,
    price: "ETB 50,000",
    description: "A compact cashless vending machine for offices, campuses, shops, and focused retail spaces.",
    details: ["Cashless checkout ready", "Configurable product layout", "Remote machine monitoring", "Arduino-compatible dispense control", "Company setup and quotation support"],
  },
  {
    id: "smartvend-pro",
    name: "SMARTVEND Pro",
    image: proMachineImage,
    price: "Price on request",
    description: "A larger vending format for locations that need more product variety and higher daily capacity.",
    details: ["Expanded product capacity", "Machine-owner dashboard", "Arduino-compatible dispense control"],
  },
];
