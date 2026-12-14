import compactMachineImage from "../assets/machines/smartvend-compact.svg";
import proMachineImage from "../assets/machines/smartvend-pro.svg";

// Replace the quotation labels and specification values with the approved sales sheet.
export const machineCatalog = [
  {
    id: "smartvend-compact",
    name: "SMARTVEND Compact",
    image: compactMachineImage,
    price: "Price on request",
    description: "A compact cashless vending machine for offices, campuses, shops, and focused retail spaces.",
    details: ["Cashless checkout ready", "Custom product layout", "Remote machine monitoring"],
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
