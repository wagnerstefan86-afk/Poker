"""Create database tables and optionally seed an initial admin user."""
import argparse
import os
import sys

# Allow running from backend/ directory
sys.path.insert(0, os.path.dirname(__file__))

from app.database import Base, engine, SessionLocal
from app.models import User
from app.routers.auth import hash_password


def main():
    parser = argparse.ArgumentParser(description="Initialise APC Turnierverwaltung DB")
    parser.add_argument("--admin-name", default=os.getenv("ADMIN_NAME", ""))
    parser.add_argument("--admin-password", default=os.getenv("ADMIN_PASSWORD", ""))
    args = parser.parse_args()

    print("Creating database tables …")
    Base.metadata.create_all(bind=engine)
    print("Tables created.")

    if args.admin_name and args.admin_password:
        db = SessionLocal()
        try:
            existing = db.query(User).filter(User.name == args.admin_name).first()
            if existing:
                print(f"User '{args.admin_name}' already exists – skipping.")
            else:
                user = User(
                    name=args.admin_name,
                    rolle="admin",
                    pw_hash=hash_password(args.admin_password),
                )
                db.add(user)
                db.commit()
                print(f"Admin user '{args.admin_name}' created.")
        finally:
            db.close()
    else:
        print("No --admin-name/--admin-password provided; skipping user creation.")


if __name__ == "__main__":
    main()
