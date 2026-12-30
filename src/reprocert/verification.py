from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .certificate import CERT_KIND, SUPPORTED_CERT_API_VERSIONS, compute_certificate_digest
from .claim import load_claim
from .outputs import OUTPUT_PREFIX, bind_command, bind_source, output_file, output_names
from .util import sha256_file


def load_certificate(path: str | Path) -> dict[str, Any]:
    certificate_path = Path(path)
    raw = json.loads(certificate_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Certificate root must be an object")
    if (
        raw.get("apiVersion") not in SUPPORTED_CERT_API_VERSIONS
        or raw.get("kind") != CERT_KIND
    ):
        raise ValueError("Unsupported certificate format")
    return raw


def verify_certificate(
    certificate: dict[str, Any],
    *,
    claim_path: str | Path | None = None,
    evidence_root: str | Path | None = None,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    for field in ("run", "claim", "integrity"):
        if not isinstance(certificate.get(field), dict):
            return _verification_result([_result(field, False, "object", "missing or invalid")])
    for field in ("checks", "evidence"):
        items = certificate.get(field)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            return _verification_result([_result(field, False, "object array", "missing or invalid")])
    if certificate.get("verdict") not in ("PASS", "FAIL", "INCONCLUSIVE", "ERROR"):
        return _verification_result([_result("verdict", False, "known verdict", "missing or invalid")])

    recorded = certificate.get("integrity", {}).get("certificate_sha256")
    computed = compute_certificate_digest(certificate)
    checks.append(
        _result(
            "certificate_digest",
            recorded == computed,
            recorded,
            computed,
        )
    )

    logical = _expected_verdict(certificate)
    checks.append(
        _result(
            "verdict_consistency",
            certificate.get("verdict") == logical,
            certificate.get("verdict"),
            logical,
        )
    )

    if claim_path is not None:
        claim = load_claim(claim_path)
        expected = certificate.get("claim", {}).get("sha256")
        checks.append(
            _result(
                "claim_digest",
                expected == claim.digest,
                expected,
                claim.digest,
            )
        )
        if output_names(claim.spec):
            valid = _outputs_match_claim(certificate, claim.spec)
            checks.append(_result("output_bindings", valid, True, valid))

    if evidence_root is not None:
        root = Path(evidence_root).resolve()
        directory = certificate.get("run", {}).get("output_directory")
        for record in certificate.get("evidence", []):
            rel = record.get("path")
            if not isinstance(rel, str):
                checks.append(
                    _result(
                        "evidence_path",
                        False,
                        rel,
                        "relative string",
                    )
                )
                continue

            try:
                path = (root / rel).resolve()
                path.relative_to(root)
            except (ValueError, OSError, RuntimeError):
                checks.append(
                    _result(
                        f"evidence:{rel}",
                        False,
                        record.get("sha256"),
                        "path escaped root",
                    )
                )
                continue

            if directory and rel.startswith(f"{directory}/"):
                try:
                    path = output_file(root, rel)
                except (OSError, ValueError):
                    checks.append(
                        _result(f"evidence:{rel}", False, record.get("sha256"),
                                "missing or invalid run output")
                    )
                    continue

            if not path.is_file():
                checks.append(
                    _result(
                        f"evidence:{rel}",
                        False,
                        record.get("sha256"),
                        "missing",
                    )
                )
                continue

            try:
                actual = sha256_file(path)
            except OSError:
                checks.append(
                    _result(f"evidence:{rel}", False, record.get("sha256"), "unreadable")
                )
                continue
            checks.append(
                _result(
                    f"evidence:{rel}",
                    actual == record.get("sha256"),
                    record.get("sha256"),
                    actual,
                )
            )

    return _verification_result(checks)


def _verification_result(checks: list[dict[str, Any]]) -> dict[str, Any]:
    passed = all(check["status"] == "PASS" for check in checks)
    return {
        "status": "PASS" if passed else "FAIL",
        "checks": checks,
        "trust_boundary": (
            "This verification checks certificate structure, internal "
            "consistency, and optional local file digests. It does not "
            "authenticate the producer. Verify a separate signed CI "
            "attestation when producer identity matters."
        ),
    }


def _outputs_match_claim(certificate: dict[str, Any], spec: dict[str, Any]) -> bool:
    """Check recorded paths against the declaration even after a digest reseal."""
    run = certificate["run"]
    directory = run.get("output_directory")
    if not isinstance(directory, str) or not re.fullmatch(OUTPUT_PREFIX + r"[a-z0-9_]+", directory):
        return False
    if run.get("command") != bind_command(spec["command"], directory):
        return False
    if run.get("working_directory") != str(spec.get("working_directory", ".")):
        return False
    paths = {name: f"{directory}/{name}" for name in output_names(spec)}
    declared = Counter(
        item if isinstance(item, str) else paths[item["output"]]
        for item in spec["evidence"]
    )
    recorded = [item.get("path") for item in certificate.get("evidence", [])]
    if not all(isinstance(path, str) for path in recorded):
        return False
    actual = Counter(recorded)
    if actual - declared:
        return False
    if certificate["verdict"] in {"PASS", "FAIL"} and actual != declared:
        return False
    expected = [] if certificate["verdict"] == "ERROR" else spec["checks"]
    return [
        (check.get("id"), check.get("source")) for check in certificate["checks"]
    ] == [
        (check["id"], bind_source(check["source"], paths)) for check in expected
    ]


def _expected_verdict(certificate: dict[str, Any]) -> str:
    run = certificate.get("run", {})
    if run.get("execution_error") or run.get("timed_out"):
        return "ERROR"

    accepted = run.get("accepted_exit_codes")
    if not isinstance(accepted, list) or not accepted:
        accepted = [run.get("expected_exit_code", 0)]
    if run.get("exit_code") not in accepted:
        return "ERROR"

    checks = certificate.get("checks", [])
    if certificate.get("diagnostics") or any(
        check.get("status") == "INCONCLUSIVE" for check in checks
    ):
        return "INCONCLUSIVE"
    if any(check.get("status") == "FAIL" for check in checks):
        return "FAIL"
    return "PASS"


def _result(
    name: str,
    passed: bool,
    expected: Any,
    observed: Any,
) -> dict[str, Any]:
    return {
        "name": name,
        "status": "PASS" if passed else "FAIL",
        "expected": expected,
        "observed": observed,
    }
