"""Legacy owner CLI: create the original owner or reset its password.

Run from the backend directory, next to the app package:

    cd backend
    python -m app.manage create-owner              # prompts for the password
    printf '%s' "$PASSWORD" | python -m app.manage create-owner --password-stdin

The password is never accepted as a command-line argument, so it stays out of
shell history and process listings. Resetting it also signs out every device.
"""
from __future__ import annotations

import argparse
import getpass
import sys

from . import auth
from .db import init_store


def _read_password(password_stdin: bool) -> str:
    if password_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("New owner password: ")
    if getpass.getpass("Repeat password: ") != password:
        raise SystemExit("Passwords do not match.")
    return password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-owner", help="create the owner or reset its password")
    create.add_argument("--password-stdin", action="store_true", help="read the password from stdin")
    args = parser.parse_args(argv)

    if args.command == "create-owner":
        password = _read_password(args.password_stdin)
        try:
            auth.set_owner_password(password)
        except ValueError as error:
            raise SystemExit(str(error)) from error
        store = init_store()
        print(f"Owner password saved in {store.label}. Existing sessions were signed out.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
