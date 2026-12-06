# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Create a local .env file with fresh random secrets.

Usage:
    python generate_keys.py            # writes .env for local development
    python generate_keys.py --print    # only prints production values

Why a script: secrets must never be typed into the code or committed to
Git. This script uses the operating system's secure random generator
(the `secrets` module and Fernet.generate_key) so every installation gets
its own keys.

The script will NOT overwrite an existing .env file, because replacing the
encryption key would make every encrypted case unreadable.
"""

import argparse
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent  # project root, where .env belongs


def build_values():
    return {
        "SECRET_KEY": secrets.token_urlsafe(48),
        "AUDIT_HMAC_KEY": secrets.token_urlsafe(48),
        "FIELD_ENCRYPTION_KEYS": Fernet.generate_key().decode("ascii"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--print", action="store_true", help="print values instead of writing .env")
    args = parser.parse_args()

    values = build_values()
    if args.print:
        for key, value in values.items():
            print(f"{key}={value}")
        return 0

    env_path = ROOT / ".env"
    if env_path.exists():
        print(".env already exists. It was not changed, to protect the existing encryption key.")
        return 1

    lines = [
        "# Local development settings. This file is listed in .gitignore.",
        "# Never commit it and never reuse these values in production.",
        "FLASK_CONFIG=development",
    ]
    lines += [f"{key}={value}" for key, value in values.items()]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Created {env_path} with new random keys.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
