# Smart Vending Machine Platform Implementation Plan

## Purpose

This document is the agreed plan for extending the Smart Vending Machine project. It should be reviewed before creating or modifying files.

The implementation must be careful, incremental, and security-first.

## Current project foundation

The project currently includes:

- React/Vite frontend
- FastAPI backend
- SQLAlchemy database models and Alembic migrations
- Chapa payment services
- Machine, slot, inventory, order, and dispense-job models
- JWT administrator authentication
- Payment and dispense-related tests
- Existing product data in `frontend/src/data/kioskProducts.js`
- Verified payment can now create an owner account and activate machine ownership

The current frontend admin page is a preview and is not yet a complete authenticated dashboard.

## Core business rule

After a machine is sold, the company must not control that machine.

The company may see limited ownership and technical information, but the owner controls the purchased machine and its business operations.

## User types and permissions

### Company administrator

Before sale, a company administrator can:

- Register a machine
- Configure the machine for delivery
- View and manage unsold company machines
- View customer orders and payment status
- Assign a machine to a buyer after confirmed payment
- Record or transfer ownership

After sale, a company administrator can only:

- See that the machine exists
- See the owner identity and contact information permitted by policy
- See which users have the machine-admin role
- See technical status such as online, offline, maintenance, or error
- See last connection time and firmware/device health information
- Provide support information

After sale, a company administrator must not be able to:

- Change the owner's products
- Change the owner's prices
- Manage the owner's inventory
- View the owner's sales or revenue unless explicitly approved as a separate business requirement
- Send commands to the machine
- Dispense products remotely
- Enter or control the owner's machine dashboard

### Machine owner

The owner can:

- View all machines assigned to the owner
- Manage products and prices for owned machines
- Manage inventory and machine slots
- View sales, orders, and revenue for owned machines
- View machine events and operational status
- Use supported remote machine controls
- Invite, remove, and manage machine-admin users
- Transfer or request transfer of ownership according to business rules

### Machine admin

A machine admin is invited by the owner and can manage only the specific machine or machines assigned to them.

Depending on the permissions granted by the owner, a machine admin may:

- Manage products
- Manage prices
- Manage inventory
- View sales and orders
- View machine health
- Use supported machine controls

A machine admin must not be able to access another owner's machine.

### Public customer

Public customers can:

- View the company website
- View machine information
- View public product or machine-purchase information
- Create an order
- Pay through Chapa
- View their own order status using a safe customer-facing flow

Public customers must not access administration, owner data, inventory-management data, or machine-control endpoints.

## Permission model

The backend must enforce permissions. Frontend visibility alone is not security.

The authorization model should include both:

1. **Role permission**: what type of user is making the request.
2. **Resource scope**: which machine, owner, or company resource the user is allowed to access.

Every protected machine operation must verify both the user's role and their relationship to the requested machine.

Recommended roles:

- `SUPER_ADMIN`: emergency/company-wide administrative setup only, subject to an explicit policy
- `COMPANY_ADMIN`: company administration and pre-sale machine management
- `COMPANY_VIEWER`: read-only company status access
- `MACHINE_OWNER`: full control of owned machines
- `MACHINE_ADMIN`: delegated control of assigned machines
- `MACHINE_VIEWER`: read-only access to assigned machines

The policy must explicitly prevent company users from controlling a sold machine, even if they have broad company permissions.

## Machine lifecycle

Recommended states:

1. `DRAFT`: machine record is being prepared.
2. `AVAILABLE`: machine can be shown for sale.
3. `ORDERED`: a customer has started a purchase.
4. `PAYMENT_PENDING`: payment has not been confirmed.
5. `SOLD`: payment is confirmed and ownership is assigned or ready for assignment.
6. `TRANSFER_PENDING`: ownership transfer is awaiting confirmation.
7. `ACTIVE_OWNER_CONTROL`: owner controls the machine.
8. `MAINTENANCE`: technical status requiring attention.
9. `RETIRED`: machine is no longer active.

Payment confirmation must happen on the backend through Chapa verification before a machine becomes sold or ownership is activated.

## Ownership workflow

1. Company registers the machine.
2. Customer views the machine on the public website.
3. Customer submits purchase information.
4. Backend creates an order and payment record.
5. Customer is sent to Chapa.
6. Backend verifies the payment with Chapa.
7. Backend marks the order as paid.
8. Backend marks the machine as sold.
9. A customer/owner account is created or activated.
10. The machine is assigned to the owner.
11. The owner receives an invitation or account setup link.
12. The owner invites machine-admin users.
13. Company access automatically becomes read-only technical/status access.

## Planned product areas

### Public company website

- Home page
- About the company
- Machine catalog
- Machine details and specifications
- Product or machine purchase information
- Contact page
- Terms, privacy, and payment information

### Customer ordering

- Machine selection
- Customer details
- Delivery information
- Order review
- Chapa checkout
- Payment success and failure pages
- Customer order-status page

### Company dashboard

- Company login
- Unsold machine management
- Customer and order overview
- Payment status
- Ownership assignment
- Owner and machine-admin identity/status view
- Technical machine status
- Audit log

The company dashboard must not expose owner-control actions for sold machines.

### Owner dashboard

- Owner login
- Owned-machine list
- Machine details
- Product and price management
- Inventory management
- Sales and revenue
- Orders and fulfillment
- Machine status and events
- Supported remote controls
- Machine-admin invitation and management

### Machine-admin dashboard

- Access only assigned machines
- Show only permissions granted by the owner
- Enforce all restrictions through backend authorization

## Security requirements

- Keep Chapa secret keys, JWT secrets, and machine tokens only in environment variables.
- Never expose secret keys in frontend code.
- Use short-lived access tokens and secure password hashing.
- Add authorization checks to every protected endpoint.
- Add machine-level ownership checks to every owner and machine-admin endpoint.
- Use separate machine credentials for machine-to-backend communication.
- Scope machine commands by machine ID and authenticated machine credential.
- Do not trust machine IDs supplied by the frontend without authorization checks.
- Record sensitive actions in audit logs.
- Protect ownership transfer and admin invitation flows.
- Validate payment status on the backend, not from browser redirects alone.
- Add rate limiting and abuse protection to login, order, and payment-related endpoints before production.
- Review CORS, HTTPS, callback URLs, and production environment variables before deployment.
- Do not commit `.env` files or local databases.

## Initial audit findings

The current project has useful foundations but requires authorization work before production:

- Existing roles are primarily company-oriented.
- Owner-to-machine assignments do not yet exist.
- Machine-owner and machine-admin roles do not yet exist.
- `require_roles()` exists but is not consistently used on all administrative endpoints.
- Some inventory, slot, machine, and order endpoints need a deliberate public/private review.
- The frontend admin page is currently a preview and needs authenticated API integration.
- The current machine model contains status data but needs ownership and lifecycle information.

## Implemented through the current increment

- Machine ownership, lifecycle, and machine-admin assignment tables have been added.
- Owner-scoped API dependencies and owner endpoints have been added.
- Company inventory and slot controls reject sold, transferred, owner-controlled, and retired machines.
- Orders now capture purchaser name and email for ownership activation.
- A verified paid machine order creates or reuses a `MACHINE_OWNER` account, creates an active ownership record, and moves the machine to `ACTIVE_OWNER_CONTROL`.
- Repeated payment reconciliation reuses the existing ownership record and does not create a duplicate assignment.
- New owner accounts receive a one-time, expiring activation token and can set a password through `/api/admin/auth/activate-owner`.
- The purchaser identity migration is `c7d8e9f0a1b2_add_order_customer_identity.py`.

## Implementation phases

### Phase 0: Security and authorization design

- Confirm the permission matrix.
- Inventory every backend endpoint.
- Classify each endpoint as public, company-only, owner-only, machine-admin, machine-viewer, or machine-device.
- Add authorization tests before changing business behavior.
- Decide exactly which technical status fields the company may see after sale.

### Phase 1: Database ownership model

- Add customer/owner account model if required by the existing account design.
- Add machine ownership records.
- Add machine lifecycle/sale fields.
- Add machine-admin assignments.
- Add invitation and assignment status fields.
- Add ownership and permission audit records.
- Create and test an Alembic migration.

### Phase 2: Backend authorization

- Add role-aware authorization dependencies.
- Add machine-scope authorization helpers.
- Protect products, prices, inventory, slots, orders, sales, events, and commands.
- Add company read-only status endpoints.
- Ensure sold machines cannot be controlled by company users.
- Ensure owners cannot access other owners' machines.
- Ensure machine admins can access only assigned machines.

### Phase 3: Payment and ownership activation

- Review existing Chapa initiation, callback, webhook, and verification flow.
- Make payment verification idempotent.
- Link paid machine orders to machine ownership.
- Prevent duplicate assignment or duplicate fulfillment.
- Add tests for payment success, failure, retry, and replay scenarios.

Current status: payment verification and idempotent dispense fulfillment are implemented. Paid orders now activate ownership when purchaser identity is present, and new owners can activate their account with a one-time setup token. Email delivery of that token, ownership transfer, and full API-level replay tests remain.

### Phase 4: Dashboards and public pages

- Add company pages and machine descriptions.
- Connect the public catalog to safe backend data.
- Build the company dashboard.
- Build the owner dashboard.
- Build machine-admin management.
- Add route guards, loading states, and unauthorized states.

### Phase 5: Machine connectivity

- Use unique credentials per machine.
- Authenticate machine status reporting.
- Authenticate machine commands.
- Scope every command to one machine.
- Add heartbeat and last-seen handling.
- Add event and command audit trails.
- Define behavior for offline machines and failed commands.

### Phase 6: Testing and deployment

- Run backend unit and API tests.
- Test every role against every protected endpoint.
- Test cross-owner access denial.
- Test company post-sale read-only behavior.
- Test Chapa production configuration safely.
- Build the frontend.
- Deploy frontend, backend, and database on Render.
- Configure environment variables through Render.
- Configure HTTPS, CORS, callback URLs, and health checks.
- Perform a complete order-to-ownership test.

## Deployment target

Recommended initial deployment:

- One frontend service
- One FastAPI backend service
- One managed production database
- One protected `/company` dashboard
- One protected `/owner` dashboard
- One protected machine-admin area
- Chapa credentials stored only in backend environment variables

The frontend and backend may be split into separate services later if scale or security requirements justify it.

## Rules for future edits

Before changing files:

1. Read this plan.
2. Inspect the current implementation.
3. Check for uncommitted user changes.
4. Make the smallest safe change for the current phase.
5. Add or update tests for security-sensitive behavior.
6. Run focused validation.
7. Review the diff for accidental data exposure.
8. Do not skip authorization because a frontend button is hidden.

No implementation work should bypass the ownership and permission rules defined in this document.
