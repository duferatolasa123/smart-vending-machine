# Provision a role-specific workspace login

This procedure connects locally to the Render PostgreSQL database, applies the
repository's Alembic migrations, and creates one account for exactly one
workspace role: company administrator, machine owner, or machine administrator.
It does not use or require Render Shell. Company and owner accounts must use
separate credentials; one role cannot sign into the other workspace.

## Prepare a local database connection

In the Render dashboard, open the PostgreSQL resource and copy its **External
Database URL** from the Connect area. External URLs are for connections from
outside Render and require TLS. Add the URL to the repository-root `.env` file
(which is gitignored), using SQLAlchemy's psycopg driver scheme:

```dotenv
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/DATABASE?sslmode=require
```

Never paste the connection URL into chat or commit it. The provisioning script
refuses to run against SQLite and never prints the configured URL.

## Run the provisioning flow

Activate the project's Python environment, then run this from the repository root:

```powershell
python backend/scripts/provision_workspace_user.py
```

The script asks you to confirm the Render target, upgrades the database to the
latest Alembic revision, and prompts for the account name, email, and password
interactively. The password is hashed; it is not printed or stored in plaintext.
Choose exactly one role when prompted. Owner access is offered only for
machines with no current owner; the script never transfers an existing
ownership record. Machine-admin access is granted only for the machine codes
explicitly selected. A company administrator receives company access and does
not receive owner credentials or machine ownership automatically.
