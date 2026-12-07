"""Command line of the Evidence Store API v1.

GitHub remains the restitution channel of the CLI: every command prints one
JSON object, and the terminal ``RESULT`` is written by the agent on the
GitHub issue, referencing the checkpoint that the CLI published or read.

Commands:

* ``publish``   — publish an immutable checkpoint revision (idempotent);
* ``current``   — read the current checkpoint in one call;
* ``revisions`` — list every published revision of a checkpoint;
* ``revision``  — read one revision by its durable identifier;
* ``evidence``  — read one proof by its durable identifier;
* ``health``    — service liveness and canonical pin;
* ``contract``  — the machine-readable v1 contract.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from .client import EvidenceStoreClient, EvidenceStoreError

#: Default address of the DEV service on the NUC.
DEFAULT_URL = "http://127.0.0.1:8100"


def _emit(value: Any) -> None:
    print(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, default=str))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evidence-store",
        description="Evidence Store API v1 — stable checkpoint transport (DEV)",
    )
    parser.add_argument("--url", default=DEFAULT_URL,
                        help="base address of the Evidence Store API")
    parser.add_argument("--timeout", type=float, default=10.0,
                        help="request timeout in seconds")
    sub = parser.add_subparsers(dest="command", required=True)

    publish = sub.add_parser("publish", help="publish an immutable checkpoint revision")
    publish.add_argument("--tenant", required=True)
    publish.add_argument("--environment", required=True)
    publish.add_argument("--mission-id", required=True)
    publish.add_argument("--step-id", required=True)
    publish.add_argument("--expected-revision", type=int, required=True)
    publish.add_argument("--idempotency-key", required=True)
    publish.add_argument("--state", required=True)
    publish.add_argument("--role", required=True)
    publish.add_argument("--native-ref", required=True)
    publish.add_argument("--session-id")
    publish.add_argument("--sha")
    publish.add_argument("--next-action")
    publish.add_argument("--budget-remaining-seconds", type=float)
    publish.add_argument("--lot")
    publish.add_argument("--attempt", type=int)
    publish.add_argument("--publisher")
    publish.add_argument("--observed-at")
    publish.add_argument("--evidence-ref", action="append", default=[],
                         help="durable identifier of a proof (repeatable)")

    current = sub.add_parser("current", help="read the current checkpoint")
    current.add_argument("--tenant", required=True)
    current.add_argument("--environment", required=True)
    current.add_argument("--mission-id", required=True)
    current.add_argument("--step-id", required=True)

    revisions = sub.add_parser("revisions", help="list every published revision")
    revisions.add_argument("--tenant", required=True)
    revisions.add_argument("--environment", required=True)
    revisions.add_argument("--mission-id", required=True)
    revisions.add_argument("--step-id", required=True)

    revision = sub.add_parser("revision", help="read one revision by its identifier")
    revision.add_argument("--tenant", required=True)
    revision.add_argument("--environment", required=True)
    revision.add_argument("--revision-id", required=True)

    evidence = sub.add_parser("evidence", help="read one proof by its identifier")
    evidence.add_argument("--tenant", required=True)
    evidence.add_argument("--environment", required=True)
    evidence.add_argument("--evidence-id", required=True)

    sub.add_parser("health", help="service liveness and canonical pin")
    sub.add_parser("contract", help="machine-readable v1 contract")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    client = EvidenceStoreClient(args.url, timeout=args.timeout)
    try:
        if args.command == "health":
            _emit(client.health())
            return 0
        if args.command == "contract":
            _emit(client.contract())
            return 0
        if args.command == "publish":
            refs = [{"id": ref} for ref in (args.evidence_ref or [])]
            answer = client.publish(
                args.tenant, args.environment, args.mission_id, args.step_id,
                expected_revision=args.expected_revision,
                idempotency_key=args.idempotency_key,
                state=args.state,
                role=args.role,
                native_ref=args.native_ref,
                session_id=args.session_id,
                sha=args.sha,
                next_action=args.next_action,
                budget_remaining_seconds=args.budget_remaining_seconds,
                lot=args.lot,
                attempt=args.attempt,
                publisher=args.publisher,
                observed_at=args.observed_at,
                evidence_refs=refs,
            )
            _emit(answer)
            return 0
        if args.command == "current":
            checkpoint = client.current(args.tenant, args.environment,
                                        args.mission_id, args.step_id)
            _emit({"checkpoint": checkpoint.__dict__})
            return 0
        if args.command == "revisions":
            revisions = client.revisions(args.tenant, args.environment,
                                          args.mission_id, args.step_id)
            _emit({"revisions": [revision.__dict__ for revision in revisions]})
            return 0
        if args.command == "revision":
            checkpoint = client.revision(args.revision_id, tenant=args.tenant,
                                         environment=args.environment)
            _emit({"checkpoint": checkpoint.__dict__})
            return 0
        if args.command == "evidence":
            _emit({"evidence": client.evidence(args.evidence_id, tenant=args.tenant,
                                                environment=args.environment)})
            return 0
    except EvidenceStoreError as exc:
        _emit({"error": {"code": exc.code, "message": exc.message,
                         "details": exc.details}})
        return 2
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
