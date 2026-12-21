const products = [
  { slotCode: "A1", key: "water", name: "Water 1 L", price: 60, asset: "water-1l", color: "water" },
  { slotCode: "A2", key: "mirinda", name: "Mirinda", price: 80, asset: "mirinda", color: "mirinda" },
  { slotCode: "A3", key: "cocacola", name: "Coca-Cola", price: 80, asset: "cocacola", color: "cola" },
  { slotCode: "A4", key: "chips", name: "Chips", price: 40, asset: "sunchips", color: "chips" },
  { slotCode: "A5", key: "chocolate", name: "Chocolate", price: 60, asset: "chocolate", color: "chocolate" },
  { slotCode: "A6", key: "cappuccino", name: "Cappuccino", price: 20, asset: "cappuchino", color: "cappuccino" },
];

const productAssetUrls = import.meta.glob("../assets/products/*.{png,jpg,jpeg,webp}", {
  eager: true,
  import: "default",
  query: "?url",
});

function normalizeName(value) {
  return value.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]/g, "");
}

function productProfile(productName) {
  const name = normalizeName(productName);
  return products.find(product => {
    if (product.key === "cocacola") return name.includes("cocacola") || name === "coke" || name.includes("cola");
    if (product.key === "cappuccino") return name.includes("cappuccino") || name.includes("cappucino") || name.includes("cappuchino");
    return name.includes(product.key);
  }) || null;
}

function profileForProduct(product) {
  const slotProfile = products.find(profile => profile.slotCode === product.slot_code);
  return slotProfile || productProfile(product.name);
}

function bundledImage(profile) {
  return productAssetUrls[`../assets/products/${profile.asset}.png`]
    || productAssetUrls[`../assets/products/${profile.asset}.jpg`]
    || productAssetUrls[`../assets/products/${profile.asset}.jpeg`]
    || productAssetUrls[`../assets/products/${profile.asset}.webp`]
    || "";
}

export function toKioskProduct(product) {
  const profile = profileForProduct(product) || {
    slotCode: product.slot_code,
    key: `custom-${product.product_id}`,
    name: product.name,
    asset: "",
    color: "custom",
  };
  return {
    ...product,
    // Product name and price come from the catalog API (database). This profile
    // supplies only kiosk presentation and the bundled photo.
    name: product.name,
    price: product.price,
    // Bundled Vite assets are emitted with valid hashed URLs. Legacy database
    // paths such as /assets/products/mirinda.jpg are not in frontend/public,
    // so they 404 when used directly by the kiosk.
    kioskImage: bundledImage(profile) || product.image_data || product.image_path || "",
    kioskColor: profile.color,
    kioskOrder: products.indexOf(profile),
  };
}

export function sortKioskProducts(items) {
  return [...items].sort((left, right) => left.kioskOrder - right.kioskOrder);
}
