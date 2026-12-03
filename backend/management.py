"""
CareTrace – Management CLI.

Usage:
    python backend/management.py create-demo
    python backend/management.py create-patient --name "Alice" --email alice@example.com --password secret

This script initialises the database tables (safe / idempotent) before
performing any write operation, so it can be run against a fresh database.
"""

import argparse
import getpass
import sys

# Ensure the project root is on the path when run directly.
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database import initialize_all_tables
from backend.services.auth_service import get_patient_by_email, register_patient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_patient(name: str, email: str, password: str, mobile: str | None = None) -> None:
    """Register one patient account and print a summary."""
    initialize_all_tables()
    existing = get_patient_by_email(email)
    if existing:
        print(f"[INFO] Account already exists for {email!r} (id={existing['id']}). No changes made.")
        return

    patient = register_patient(name=name, email=email, password=password, mobile=mobile)
    print("=" * 60)
    print("  Patient account created successfully")
    print("=" * 60)
    print(f"  ID     : {patient['id']}")
    print(f"  Name   : {patient['name']}")
    print(f"  Email  : {patient['email']}")
    if mobile:
        print(f"  Mobile : {patient.get('mobile', '-')}")
    print("=" * 60)
    print("  Password is stored as a bcrypt hash. Keep it safe.")
    print("=" * 60)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_create_demo(args: argparse.Namespace) -> None:  # noqa: ARG001
    """Create the standard demo account for local development."""
    _create_patient(
        name="Demo Patient",
        email="demo@caretrace.local",
        password="CareTrace2024!",
        mobile=None,
    )
    print()
    print("  Demo login credentials:")
    print("    Email    : demo@caretrace.local")
    print("    Password : CareTrace2024!")
    print()
    print("  IMPORTANT: Change the password before exposing this instance")
    print("  to any network. This account is for local testing only.")


def cmd_create_patient(args: argparse.Namespace) -> None:
    """Create a new patient account from CLI arguments."""
    password = args.password
    if not password:
        password = getpass.getpass("Password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("[ERROR] Passwords do not match.", file=sys.stderr)
            sys.exit(1)

    _create_patient(
        name=args.name,
        email=args.email,
        password=password,
        mobile=args.mobile,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python backend/management.py",
        description="CareTrace management commands.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create-demo
    subparsers.add_parser(
        "create-demo",
        help="Create the standard demo patient account for local development.",
    )

    # create-patient
    p = subparsers.add_parser(
        "create-patient",
        help="Create a new patient account.",
    )
    p.add_argument("--name", required=True, help="Full name of the patient.")
    p.add_argument("--email", required=True, help="Email address (used for login).")
    p.add_argument(
        "--password",
        default="",
        help="Password (will prompt if not provided).",
    )
    p.add_argument("--mobile", default=None, help="Optional mobile number.")

    return parser


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()

    handlers = {
        "create-demo": cmd_create_demo,
        "create-patient": cmd_create_patient,
    }
    handlers[args.command](args)
