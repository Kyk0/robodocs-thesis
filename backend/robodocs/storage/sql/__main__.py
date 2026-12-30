"""Command line of the accounts database."""

import argparse
import getpass
import logging
import sys

from robodocs.config import get_settings
from robodocs.server.auth.passwords import PasswordHasher
from robodocs.server.common.exceptions import AccountError
from robodocs.server.users.service import UserService
from robodocs.storage.sql import migrate
from robodocs.storage.sql import session as db


def create_admin(url: str | None, username: str) -> None:
    settings = get_settings()
    url = url or settings.paths.accounts_url
    migrate.upgrade_url(url, "head")
    password = getpass.getpass("Password: ")
    if getpass.getpass("Again: ") != password:
        sys.exit("the passwords differ")
    engine = db.make_engine(url)
    try:
        with db.session_scope(db.make_session_factory(engine)) as session:
            hasher = PasswordHasher(min_length=settings.auth.min_password_length)
            UserService(session, hasher).bootstrap_admin(username, password)
    except AccountError as error:
        sys.exit(str(error))
    finally:
        engine.dispose()
    print(f"admin {username} created; sign in and turn on 2FA under Account")


def reset_password(url: str | None, username: str, reset_two_factor: bool) -> None:
    settings = get_settings()
    engine = db.make_engine(url or settings.paths.accounts_url)
    try:
        with db.session_scope(db.make_session_factory(engine)) as session:
            hasher = PasswordHasher(min_length=settings.auth.min_password_length)
            password = UserService(session, hasher).recover(username, reset_two_factor)
    except AccountError as error:
        sys.exit(str(error))
    finally:
        engine.dispose()
    print(password)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m robodocs.storage.sql")
    commands = parser.add_subparsers(dest="command", required=True)
    upgrade = commands.add_parser(
        "upgrade", help="adopt an old database if needed, then run the migrations"
    )
    upgrade.add_argument("--url", help="database URL; default from ROBODOCS_DATABASE_URL")
    upgrade.add_argument("--revision", default="head")
    admin = commands.add_parser("create-admin", help="create the first admin")
    admin.add_argument("username")
    admin.add_argument("--url", help="database URL; default from the app settings")
    reset = commands.add_parser(
        "reset-password", help="print a one-time password for a user (admins too)"
    )
    reset.add_argument("username")
    reset.add_argument("--reset-2fa", action="store_true", help="also remove the user's 2FA")
    reset.add_argument("--url", help="database URL; default from the app settings")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.command == "upgrade":
        migrate.upgrade_url(args.url, args.revision)
    elif args.command == "create-admin":
        create_admin(args.url, args.username)
    else:
        reset_password(args.url, args.username, args.reset_2fa)


if __name__ == "__main__":
    main()
