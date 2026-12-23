"""Resolution of the canonical Evidence Store primitives (tvnv/axon-execution-mcp#770).

The Evidence Store API v1 does **not** re-implement the canonical evidence
layer.  It reuses it: the contract helpers, the record type and the
append-only SQLite store all come from ``services.monitor`` of
``tvnv/axon-execution-mcp``, pinned to the reviewed revision of the
integration proof #819.

Pinning is by **content digest**, not by "whatever is on the branch":

* the canonical files are verified byte-for-byte before they are imported;
* a checkout whose ``services/monitor`` differs (older branch, local edit,
  partial merge) is *rejected* rather than silently used;
* when no verified checkout is found, the caller gets an explicit error
  telling how to materialise the pin.

The canonical pin is materialised by ``scripts/fetch-canonical.sh`` (a
read-only ``git archive`` of the pinned revision) so that neither the
service nor its tests ever depend on a moving branch.
"""

from __future__ import annotations

import hashlib
import importlib
import os
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

#: Repository that owns the canonical evidence layer.
CANONICAL_REPOSITORY = "tvnv/axon-execution-mcp"

#: Revision of the canonical layer this service is written against.
#: ``65424da5`` is the ``dev`` head that integrates #819 (the P2 residual of
#: #770); ``ba1cf9e8`` is the review SHA of that same integration, named by
#: the Genbutsu criteria of #45.  Both carry byte-identical
#: ``services/monitor`` files, which the digest pin below enforces.
CANONICAL_REVISION = "f2d2c564657dd32b351b669e7dff649bffb957c3"
CANONICAL_REVIEW_REVISION = "ba1cf9e84a42517354e241fa36119d407b0e47d6"

#: SHA-256 of every canonical file the service is allowed to rely on.
CANONICAL_DIGESTS: dict[str, str] = {
    "services/__init__.py":
        "c3f13c40ae919ef292bd4f3ae9e0def01091576eab026e1ddd1f98834e8e5825",
    "services/monitor/__init__.py":
        "abc25fe6c7f413641d481a645eb364045a946fa5b55ccaf5117cdfff052e5db7",
    "services/monitor/contract.py":
        "048f0a482d351d1f999ada5467574bf1459ad5606ce2c5dd11afde2c9307fa07",
    "services/monitor/store.py":
        "de4e8240035af8f80c777a23bd8991eb12a47f4756f5c138c73447fed0a907cd",
    # F01 (T05 incremental): the Evidence Store contract is maintained in
    # CORE and materialised here, never re-implemented.
    "services/evidence_store/contract.py":
        "f97041bcc57962a3e58a4c4753064a5ad32dc0a5798ea49c0cdefd474c884e2f",
    "services/evidence_store/client.py":
        "dccbb4052bc1d313f2ea811288bcec487ae98795cb14480c7c5813f83eea6af8",
    "services/evidence_store/service.py":
        "634d0fe9d3d4dc839a9aea3988498d9ef108b44218801c82b88cba286b304ab0",
}

#: Environment variable that pins the canonical checkout explicitly.
CANONICAL_ROOT_ENV = "AXON_CANONICAL_ROOT"

#: Candidate roots searched when the environment variable is absent.
DEFAULT_CANONICAL_ROOTS: tuple[str, ...] = (
    "/home/van/axon/platform/axon-execution-mcp",
    "/opt/axon-evidence-store/canonical/axon-execution-mcp",
)


class CanonicalUnavailable(RuntimeError):
    """The pinned canonical evidence layer could not be resolved."""


@dataclass(frozen=True)
class CanonicalPin:
    """The verified canonical source the service is running against."""

    root: Path
    revision: str
    repository: str
    digests: dict[str, str]

    def describe(self) -> dict[str, str]:
        return {
            "repository": self.repository,
            "revision": self.revision,
            "root": str(self.root),
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _candidate_roots(explicit: str | None = None) -> Iterable[Path]:
    if explicit:
        yield Path(explicit)
        return
    from_env = os.environ.get(CANONICAL_ROOT_ENV)
    if from_env:
        yield Path(from_env)
    for candidate in DEFAULT_CANONICAL_ROOTS:
        yield Path(candidate)


def _verify(root: Path) -> bool:
    """True when ``root`` carries every canonical file at the pinned digest."""
    for relative, expected in CANONICAL_DIGESTS.items():
        candidate = root / relative
        if not candidate.is_file():
            return False
        try:
            if _sha256(candidate) != expected:
                return False
        except OSError:
            return False
    return True


def _module_origin(module: ModuleType) -> Path | None:
    origin = getattr(module, "__file__", None)
    return Path(origin).resolve() if origin else None


def _assert_module_origin(module: ModuleType, relative: str, root: Path) -> None:
    """Refuse a canonical module that does not come from the pinned root.

    The import happens through ``sys.path``, but Python resolves a submodule
    through the *parent package* it has already imported.  A ``services``
    package imported from somewhere else therefore wins over the pinned
    root — the pin would then be advertised but not honoured.  The origin of
    every module actually used is therefore checked.
    """
    origin = _module_origin(module)
    if origin is None:
        raise CanonicalUnavailable(
            "the canonical module " + relative + " has no file origin; refusing "
            "to use a canonical layer whose provenance cannot be established."
        )
    try:
        origin.relative_to(root)
    except ValueError:
        raise CanonicalUnavailable(
            "the canonical module " + relative + " was imported from " + str(origin)
            + " instead of the pinned root " + str(root)
            + "; refusing to use a canonical evidence layer that is not the "
            "pinned one."
        ) from None


def resolve_canonical_root(explicit: str | None = None) -> CanonicalPin:
    """Return the verified canonical checkout, or raise :class:`CanonicalUnavailable`.

    ``explicit`` wins over ``AXON_CANONICAL_ROOT``; otherwise the default
    roots are searched.  A root that exists but does not match the pinned
    digests is *skipped*, and the error message says so, because that is
    the common case (an older local branch of the canonical repository).
    """
    rejected: list[str] = []
    for candidate in _candidate_roots(explicit):
        if not candidate.is_dir():
            continue
        if _verify(candidate):
            return CanonicalPin(
                root=candidate.resolve(),
                revision=CANONICAL_REVISION,
                repository=CANONICAL_REPOSITORY,
                digests=dict(CANONICAL_DIGESTS),
            )
        rejected.append(str(candidate))
    detail = ""
    if rejected:
        detail = (
            " Rejected (digest mismatch, i.e. not the pinned canonical "
            "revision): " + ", ".join(rejected) + "."
        )
    raise CanonicalUnavailable(
        "The canonical evidence layer (tvnv/axon-execution-mcp@"
        + CANONICAL_REVISION[:12]
        + ") was not found in a verified state. Materialise it with "
        "scripts/fetch-canonical.sh, or set "
        + CANONICAL_ROOT_ENV
        + " to a checkout whose services/monitor matches the pinned digests."
        + detail
    )


def load_canonical(explicit: str | None = None) -> CanonicalPin:
    """Import the canonical ``services.monitor`` package from the pinned pin.

    The import is performed by path insertion, so the service never depends
    on the canonical repository being installed in site-packages.  After the
    import, the origin of every module actually used is checked: a canonical
    layer imported from anywhere else is refused rather than advertised as
    the pinned one.
    """
    pin = resolve_canonical_root(explicit)
    root = str(pin.root)
    if root not in sys.path:
        sys.path.insert(0, root)
    store_module = importlib.import_module("services.monitor.store")
    contract_module = importlib.import_module("services.monitor.contract")
    # The parent packages decide where the submodules come from: check them
    # too, otherwise a `services` package imported elsewhere wins silently.
    for name in ("services", "services.monitor"):
        package = sys.modules.get(name)
        if package is None:  # pragma: no cover - defensive
            raise CanonicalUnavailable(
                "the canonical package " + name + " is not imported; refusing "
                "to use a canonical layer whose provenance is unknown."
            )
        paths = list(getattr(package, "__path__", []) or [])
        for path in paths:
            resolved = Path(path).resolve()
            try:
                resolved.relative_to(pin.root)
            except ValueError:
                raise CanonicalUnavailable(
                    "the canonical package " + name + " resolves to "
                    + str(resolved) + " instead of the pinned root "
                    + str(pin.root) + "; refusing to use a canonical "
                    "evidence layer that is not the pinned one."
                ) from None
    _assert_module_origin(store_module, "services.monitor.store", pin.root)
    _assert_module_origin(contract_module, "services.monitor.contract", pin.root)
    # The bytes actually loaded must match the pin: a file could have been
    # modified between the digest check and the import.
    for relative, expected in CANONICAL_DIGESTS.items():
        actual = _sha256(pin.root / relative)
        if actual != expected:
            raise CanonicalUnavailable(
                "the canonical file " + relative + " changed after the pin was "
                "verified; refusing to use a canonical evidence layer that is "
                "not the pinned one."
            )
    return pin


def canonical_modules(pin: CanonicalPin) -> tuple[ModuleType, ModuleType]:
    """Return ``(store_module, contract_module)`` of the canonical layer."""
    return (
        importlib.import_module("services.monitor.store"),
        importlib.import_module("services.monitor.contract"),
    )


#: The canonical primitives the API relies on.  The list is asserted at
#: start-up: a canonical layer that does not expose them is refused rather
#: than used in a degraded way.
REQUIRED_CONTRACT_SYMBOLS = (
    "CONTRACT_VERSION",
    "DECLARED",
    "EvidenceContractError",
    "EvidenceRecord",
    "canonical_environment",
    "canonical_json",
    "canonical_tenant",
    "ensure_safe_structural_identifier",
    "normalize_timestamp",
    "sha256_hex",
    "utc_now",
)

#: The canonical store primitives the API relies on.
#:
#: ``_insert_record`` is the canonical *append* primitive: it assigns the
#: revision of the record chain, computes the canonical fingerprint and the
#: durable identifier, and enforces the canonical uniqueness constraints.
#: The API calls it instead of re-implementing the schema, so the canonical
#: storage keeps a single writer and a single definition of a revision.
#:
#: ``_conn`` and ``_lock`` are the canonical connection and lock: the
#: compare-and-swap of a publication needs the head check and the append to
#: happen in ONE transaction, which requires driving the canonical
#: connection directly.
REQUIRED_STORE_SYMBOLS = ("EvidenceStore",)
REQUIRED_STORE_METHODS = ("_insert_record",)
REQUIRED_STORE_INSTANCE_ATTRIBUTES = ("_conn", "_lock")


def assert_canonical_capabilities(pin: CanonicalPin) -> tuple[ModuleType, ModuleType]:
    """Verify that the pinned canonical layer exposes the expected primitives.

    The pin is by content digest, so the shape of the canonical layer is
    fixed.  This assertion turns a silent divergence into a fail-closed
    start-up error.
    """
    store_module, contract_module = canonical_modules(pin)
    missing_contract = [name for name in REQUIRED_CONTRACT_SYMBOLS
                        if not hasattr(contract_module, name)]
    if missing_contract:
        raise CanonicalUnavailable(
            "the canonical contract does not expose "
            + ", ".join(missing_contract)
            + "; the Evidence Store API requires them."
        )
    missing_store = [name for name in REQUIRED_STORE_SYMBOLS
                     if not hasattr(store_module, name)]
    if missing_store:
        raise CanonicalUnavailable(
            "the canonical store does not expose "
            + ", ".join(missing_store)
            + "; the Evidence Store API requires them."
        )
    missing_methods = [name for name in REQUIRED_STORE_METHODS
                       if not hasattr(store_module.EvidenceStore, name)]
    if missing_methods:
        raise CanonicalUnavailable(
            "the canonical store does not expose the method(s) "
            + ", ".join(missing_methods)
            + "; the Evidence Store API requires them."
        )
    # The connection and the lock are instance attributes: check them on a
    # throw-away instance rather than on the class.
    probe = store_module.EvidenceStore(":memory:")
    try:
        missing_attributes = [name for name in REQUIRED_STORE_INSTANCE_ATTRIBUTES
                              if not hasattr(probe, name)]
    finally:
        probe.close()
    if missing_attributes:
        raise CanonicalUnavailable(
            "the canonical store instance does not expose "
            + ", ".join(missing_attributes)
            + "; the Evidence Store API requires them."
        )
    return store_module, contract_module

