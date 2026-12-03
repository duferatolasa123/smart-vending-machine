
import os
import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models.admins import Admin
from app.models.roles import Role
from app.security.password import hash_password

def main():
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    full_name = os.getenv("BOOTSTRAP_ADMIN_NAME", "").strip()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")

    if not email or not full_name or len(password) < 12:
        print("Admin bootstrap configuration is incomplete.")
        sys.exit(1)

    db = SessionLocal()

    try:
        existing = db.scalar(
            select(Admin).where(Admin.email == email)
        )

        if existing:
            print("Admin already exists. No changes made.")
            return

        admin = Admin(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print("Bootstrap administrator created successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

if __name__ == "__main__":
    main()
