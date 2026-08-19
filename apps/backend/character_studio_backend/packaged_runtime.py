"""Self-contained backend and worker entrypoint used by the Windows runtime bundle."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from typing import Sequence

from .db.database import database_url_for
from .runtime_paths import (
    bundled_resource_root,
    default_data_root,
    default_model_cache_root,
)


def apply_migrations(data_root: Path, resource_root: Path | None = None) -> None:
    """Upgrade the application database using source or bundled Alembic resources."""
    from alembic import command
    from alembic.config import Config

    resources = resource_root or bundled_resource_root()
    config_path = resources / "alembic.ini"
    migrations_path = resources / "migrations"
    if not config_path.is_file():
        raise RuntimeError(f"Bundled Alembic configuration is missing: {config_path}")
    if not migrations_path.is_dir():
        raise RuntimeError(f"Bundled migration directory is missing: {migrations_path}")

    config = Config(str(config_path))
    config.set_main_option("script_location", str(migrations_path))
    config.set_main_option("sqlalchemy.url", database_url_for(data_root))
    command.upgrade(config, "head")


def _port(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65_535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def _run_backend(args: argparse.Namespace) -> int:
    data_root = Path(args.data_dir).expanduser().resolve()
    model_cache_root = Path(args.model_cache_dir).expanduser().resolve()
    os.environ["CHARACTER_STUDIO_DATA_DIR"] = str(data_root)
    os.environ["CHARACTER_STUDIO_MODEL_CACHE_DIR"] = str(model_cache_root)
    apply_migrations(data_root)

    import uvicorn
    from .app import app as application

    uvicorn.run(
        application,
        host=args.host,
        port=args.port,
        access_log=False,
    )
    return 0


def _run_worker(args: argparse.Namespace) -> int:
    from .worker import main as worker_main

    worker_main(["--runtime-id", args.runtime_id])
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Character Studio packaged runtime")
    commands = parser.add_subparsers(dest="command", required=True)

    backend = commands.add_parser("backend", help="Apply migrations and start the local API")
    backend.add_argument("--host", default="127.0.0.1")
    backend.add_argument("--port", type=_port, default=8787)
    backend.add_argument("--data-dir", default=str(default_data_root()))
    backend.add_argument(
        "--model-cache-dir",
        default=str(default_model_cache_root(default_data_root())),
    )
    backend.set_defaults(handler=_run_backend)

    worker = commands.add_parser("worker", help="Start the isolated generation worker")
    worker.add_argument("--runtime-id", default="mock-runtime")
    worker.set_defaults(handler=_run_worker)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(argv if argv is not None else sys.argv[1:])
    if not arguments:
        arguments = ["backend"]
    args = build_parser().parse_args(arguments)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
