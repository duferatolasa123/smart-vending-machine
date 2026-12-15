# SMARTVEND Web & Kiosk Frontend

React + Vite public company website and cashless vending kiosk.

## Requirements
- Node.js 20.19+ or 22.12+
- npm

## Run
```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173.

Set `VITE_API_BASE_URL` in `frontend/.env` to the hosted backend URL. The browser kiosk should never contain backend secrets.

## Public company website

Build with `VITE_KIOSK_MODE=false` (the default in `.env.example`). The homepage at `/` is the SMARTVEND company landing page with the machine collection and company information. Public navigation intentionally has no Shop or staff-workspace menu.

## Raspberry Pi kiosk

Use a separate kiosk build based on `.env.kiosk.example`:

```powershell
Copy-Item .env.kiosk.example .env
# Set VITE_API_BASE_URL and VITE_MACHINE_ID to the real backend URL and assigned machine UUID.
npm run build
```

Launch the Raspberry Pi browser directly at `https://smart-vending-machine-1-ls9m.onrender.com/shop`. The `/shop` screen has no navigation back to the company website. With `VITE_KIOSK_MODE=true`, `/` redirects to `/shop` and every non-kiosk route redirects there as well; the product, checkout, payment, and order-status steps remain available to complete a vending transaction.

```powershell
npm run build
npm run preview -- --host 0.0.0.0
```

The product catalog, prices, payments, orders, and dispense jobs come from the backend API. The frontend only keeps the current cart in browser memory and uses bundled product photos for kiosk presentation.
