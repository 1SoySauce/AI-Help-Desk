import argparse
import os
from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import get_user_by_email
from app.services.demo_seed import seed_demo_data


def create_administrator(email: str, full_name: str) -> int:
    normalized_email = email.strip().lower()
    with SessionLocal() as db:
        if get_user_by_email(db, normalized_email) is not None:
            print("An account with that email already exists.")
            return 1

        password = getpass("Administrator password: ")
        confirmation = getpass("Confirm password: ")
        if password != confirmation:
            print("Passwords do not match.")
            return 1
        if not 8 <= len(password) <= 128:
            print("Password must be between 8 and 128 characters.")
            return 1

        user = User(
            email=normalized_email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            role=UserRole.ADMINISTRATOR,
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            print("An account with that email already exists.")
            return 1
    print(f"Administrator account created for {normalized_email}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Help Desk administration commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_admin = subparsers.add_parser(
        "create-admin", description="Create an administrator account"
    )
    create_admin.add_argument("--email", required=True)
    create_admin.add_argument("--name", required=True)
    seed_demo = subparsers.add_parser(
        "seed-demo", description="Create or restore synthetic portfolio demo data"
    )
    seed_demo.add_argument(
        "--reset",
        action="store_true",
        help="Replace existing data owned by the two dedicated demo accounts",
    )
    args = parser.parse_args()

    if args.command == "create-admin":
        return create_administrator(args.email, args.name)
    if args.command == "seed-demo":
        employee_password = os.environ.get("DEMO_EMPLOYEE_PASSWORD", "")
        administrator_password = os.environ.get("DEMO_ADMIN_PASSWORD", "")
        if not employee_password or not administrator_password:
            print(
                "Set DEMO_EMPLOYEE_PASSWORD and DEMO_ADMIN_PASSWORD before seeding demo data."
            )
            return 1
        try:
            with SessionLocal() as db:
                count = seed_demo_data(
                    db,
                    employee_password=employee_password,
                    administrator_password=administrator_password,
                    reset=args.reset,
                )
        except ValueError as exc:
            print(str(exc))
            return 1
        print(f"Synthetic demo restored with {count} representative tickets.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
