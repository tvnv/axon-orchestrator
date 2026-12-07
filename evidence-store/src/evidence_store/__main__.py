"""Entry point of the Evidence Store API v1 service (``python -m evidence_store``)."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys

from .canonical import CanonicalUnavailable
from .contract import API_VERSION
from .service import DEFAULT_HOST, DEFAULT_PORT, serve_forever
from .store import CheckpointStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="evidence-store-api",
        description=f"Evidence Store API v{API_VERSION} — dedicated NUC service",
    )
    parser.add_argument("--host",
                        default=os.environ.get("AXON_EVIDENCE_STORE_HOST",
                                               DEFAULT_HOST),
                        help="bind address (loopback by default)")
    parser.add_argument("--port",
                        type=int,
                        default=int(os.environ.get("AXON_EVIDENCE_STORE_PORT",
                                                   DEFAULT_PORT)),
                        help="bind port (the stable address of the service)")
    parser.add_argument("--store",
                        default=os.environ.get(
                            "AXON_EVIDENCE_STORE_DB",
                            "/var/lib/axon-evidence-store/evidence.sqlite"),
                        help="path of the canonical Evidence Store database")
    parser.add_argument("--canonical-root",
                        default=os.environ.get("AXON_CANONICAL_ROOT"),
                        help="root of the pinned canonical axon-execution-mcp checkout")
    args = parser.parse_args(argv)

    try:
        store = CheckpointStore(args.store, canonical_root=args.canonical_root)
    except CanonicalUnavailable as exc:
        print(f"evidence-store-api: {exc}", file=sys.stderr)
        return 3
    except sqlite3.OperationalError as exc:
        # A locked or unreachable database is a transient fault: report it
        # cleanly and let the supervisor restart the service, instead of
        # dying with a traceback.
        print(f"evidence-store-api: the store is unavailable: {exc}", file=sys.stderr)
        return 4

    try:
        serve_forever(store, host=args.host, port=args.port)
    except KeyboardInterrupt:  # pragma: no cover - operator interrupt
        return 0
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
