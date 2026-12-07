"""Entry point of the Evidence Store API v1 service (``python -m evidence_store``)."""

from __future__ import annotations

import argparse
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
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="bind address (loopback by default)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="bind port (the stable address of the service)")
    parser.add_argument("--store", default="/var/lib/axon-evidence-store/evidence.sqlite",
                        help="path of the canonical Evidence Store database")
    parser.add_argument("--canonical-root", default=None,
                        help="root of the pinned canonical axon-execution-mcp checkout")
    args = parser.parse_args(argv)

    try:
        store = CheckpointStore(args.store, canonical_root=args.canonical_root)
    except CanonicalUnavailable as exc:
        print(f"evidence-store-api: {exc}", file=sys.stderr)
        return 3

    try:
        serve_forever(store, host=args.host, port=args.port)
    except KeyboardInterrupt:  # pragma: no cover - operator interrupt
        return 0
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
