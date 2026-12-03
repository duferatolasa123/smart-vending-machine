
from getpass import getpass

from sqlalchemy import select

from app.database import SessionLocal
from app.models.admins import Admin
from app.models.roles import Role  # Register role model mappings
from app.security.password import hash_password

def main():
    email = input("New admin email: ").strip().lower()
    full_name = input("Admin full name: ").strip()

    if not email or not full_name:
        print("Email and full name are required.")
        return

    password = getpass("New admin password: ")
    confirm = getpass("Confirm password: ")

    if password != confirm:
        print("Passwords do not match.")
        return

    if len(password) < 12:
        print("Use a password with at least 12 characters.")
        return

    db = SessionLocal()

    try:
        admin = db.scalar(
            select(Admin).where(Admin.email == email)
        )

        if admin is None:
            admin = Admin(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                is_active=True,
            )
            db.add(admin)
            message = "New administrator created."
        else:
            admin.full_name = full_name
            admin.password_hash = hash_password(password)
            admin.is_active = True
            message = "Existing administrator password reset and account activated."

        db.commit()

        print(message)
        print("Email:", admin.email)
        print("Active:", admin.is_active)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

if __name__ == "__main__":
    main()
