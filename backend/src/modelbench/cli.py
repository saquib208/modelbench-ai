"""Operator CLI commands for local user management."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from collections.abc import Sequence

from modelbench.auth.service import create_user
from modelbench.config import get_settings
from modelbench.core.exceptions import AppError
from modelbench.core.rbac import Role
from modelbench.database.connection import Database


async def _create_user_command(args: argparse.Namespace) -> int:
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password: ")
    settings = get_settings()
    database = Database(settings.database_url)
    try:
        async with database.session() as session:
            user = await create_user(
                session,
                email=args.email,
                name=args.name,
                role=args.role,
                password=password,
            )
            print(f"Created user {user.email} ({user.role})")
            return 0
    except AppError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await database.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the modelbench operator CLI."""

    parser = argparse.ArgumentParser(prog="modelbench")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_parser = subparsers.add_parser("create-user", help="Create a local user")
    create_parser.add_argument("--email", required=True)
    create_parser.add_argument("--name", required=True)
    create_parser.add_argument(
        "--role",
        default=Role.VIEWER.value,
        choices=[role.value for role in Role],
    )
    create_parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "create-user":
        return asyncio.run(_create_user_command(args))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
