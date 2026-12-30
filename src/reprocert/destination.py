"""Keep the certificate separate from the claim and its evidence."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .claim import Claim, ClaimError


def require_separate_destination(destination: Path, protected: Iterable[Path]) -> None:
    try:
        target = destination.resolve()
        for path in protected:
            source = path.resolve()
            # Protect future files too, including paths mkdir would turn into directories.
            conflict = target == source or source in target.parents or target in source.parents
            if not conflict:
                try:
                    conflict = target.samefile(source)
                except FileNotFoundError:
                    continue
            if conflict:
                raise ClaimError(
                    "The certificate destination must be separate from the claim "
                    f"and evidence files. Conflict with {str(path)!r}."
                )
    except RuntimeError as exc:
        raise ClaimError("Cannot resolve certificate or evidence paths") from exc


def check_certificate_destination(
    claim: Claim, destination: Path, certificate: dict[str, Any] | None = None
) -> None:
    spec = claim.spec
    work = claim.path.parent / str(spec.get("working_directory", "."))
    names = {
        item if isinstance(item, str) else item["output"]
        for item in spec.get("evidence", [])
    }
    names.update(
        check["source"]["path"]
        for check in spec["checks"]
        if check["source"]["type"] not in {"stdout", "stderr", "exit_code"}
    )
    if certificate is not None:
        names.update(item["path"] for item in certificate["evidence"])
    require_separate_destination(destination, [claim.path, *(work / name for name in names)])
