import argparse
from getpass import getpass

from sqlalchemy import func, select

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an account for the hiring portal.")
    parser.add_argument("--role", choices=("admin", "employee"), default="employee")
    role = parser.parse_args().role

    name = input("Name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass("Password: ")
    if not name or not email or len(password) < 8:
        parser.error("Name and email are required; password must be at least 8 characters.")
    if not settings.mysql_user or not settings.mysql_password:
        parser.error("Set MYSQL_USER and MYSQL_PASSWORD in backend/.env first.")
    if len(settings.jwt_secret) < 32:
        parser.error("Set JWT_SECRET to a random value of at least 32 characters.")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(select(User.id).where(func.lower(User.email) == email))
        if existing is not None:
            parser.error("An account with that email already exists.")
        db.add(
            User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=role,
            )
        )
        db.commit()
    print(f"Created {role} account for {email}.")


if __name__ == "__main__":
    main()
