import argparse
import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError

from app.auth import create_user, initialize_database


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision a Dine-N-Dash user.")
    parser.add_argument("email")
    parser.add_argument("--role", choices=("user", "admin"), default="user")
    args = parser.parse_args()

    try:
        email = str(TypeAdapter(EmailStr).validate_python(args.email)).lower()
    except ValidationError:
        parser.error("Provide a valid email address.")

    password = getpass.getpass("Password (12-128 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        parser.error("Passwords do not match.")
    if not 12 <= len(password) <= 128:
        parser.error("Password must contain 12-128 characters.")

    initialize_database()
    try:
        create_user(email, password, args.role)
    except ValueError as exc:
        parser.error(str(exc))
    print("User provisioned.")


if __name__ == "__main__":
    main()
