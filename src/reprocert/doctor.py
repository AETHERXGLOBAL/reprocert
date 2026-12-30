from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import __version__
from .claim import Claim, ClaimError, load_claim
from .outputs import output_names


@dataclass(frozen=True)
class DoctorCheck:
    name: str
    status: str
    detail: str


def check_output_declarations(
    claim: Claim, *, strict_outputs: bool, allowed_static_inputs: tuple[str, ...]
) -> DoctorCheck | None:
    """Classify paths in the loaded claim without inspecting or changing files."""
    if not strict_outputs:
        if allowed_static_inputs:
            return DoctorCheck(
                "evidence_freshness", "FAIL", "--allow-static-input requires --strict-outputs"
            )
        return None

    spec = claim.spec
    outputs = output_names(spec)
    strings = {item for item in spec.get("evidence", []) if isinstance(item, str)}
    # Legacy claims can check files that are absent from spec.evidence.
    sources = {
        check["source"]["path"]
        for check in spec["checks"]
        if check["source"]["type"] not in {"stdout", "stderr", "exit_code"}
    }
    allowed = set(allowed_static_inputs)
    unexpected = allowed - strings
    unclassified = (strings | sources) - outputs - (allowed & strings)
    issues = []
    if unexpected:
        issues.append(
            "--allow-static-input must exactly match a string in spec.evidence. "
            f"Unmatched paths include {sorted(unexpected)!r}."
        )
    if unclassified:
        issues.append(
            f"Files {sorted(unclassified)!r} could predate the run. "
            "Declare each generated file as {output: PATH} in v1 spec.evidence "
            "and write it under REPROCERT_OUTPUT_DIR. For an intentional input, "
            "list it as a string and use --allow-static-input PATH."
        )
    if issues:
        return DoctorCheck("evidence_freshness", "FAIL", " ".join(issues))
    return DoctorCheck(
        "evidence_freshness",
        "PASS",
        f"Declared run outputs = {len(outputs)}, allowed static inputs = {len(allowed)}",
    )


def run_doctor(
    root: str | Path = ".",
    *,
    claim_path: str | Path | None = None,
    require_docker: bool = False,
    strict_outputs: bool = False,
    allowed_static_inputs: tuple[str, ...] = (),
) -> dict[str, Any]:
    project_root = Path(root).resolve()
    checks: list[DoctorCheck] = []

    checks.append(
        DoctorCheck(
            "python",
            "PASS" if sys.version_info >= (3, 11) else "FAIL",
            f"{sys.version.split()[0]} (requires >=3.11)",
        )
    )
    checks.append(DoctorCheck("reprocert", "PASS", f"aetherx-reprocert {__version__}"))

    writable = project_root.is_dir() and os.access(project_root, os.W_OK)
    checks.append(
        DoctorCheck(
            "project_directory",
            "PASS" if writable else "FAIL",
            str(project_root),
        )
    )

    git = shutil.which("git")
    if git:
        inside = _git_inside(project_root)
        checks.append(
            DoctorCheck(
                "git",
                "PASS" if inside else "WARN",
                "repository detected" if inside else "git installed; target is not a git work tree",
            )
        )
    else:
        checks.append(
            DoctorCheck(
                "git",
                "WARN",
                "git executable not found; local ReproCert execution still works",
            )
        )

    resolved_claim = (
        Path(claim_path)
        if claim_path is not None
        else project_root / "reprocert.yml"
    )
    if not resolved_claim.is_absolute():
        resolved_claim = project_root / resolved_claim
    resolved_claim = resolved_claim.resolve()

    claim = None
    if resolved_claim.is_file():
        try:
            claim = load_claim(resolved_claim)
            checks.append(
                DoctorCheck(
                    "claim",
                    "PASS",
                    f"{claim.claim_id} ({resolved_claim})",
                )
            )
            legacy_file = {
                "benchmark-threshold": "benchmark.json",
                "pytest-quality-gate": "reprocert-junit.xml",
                "pytest-native": ".reprocert-pytest-junit.xml",
            }.get(claim.claim_id)
            preflight = check_output_declarations(
                claim,
                strict_outputs=strict_outputs,
                allowed_static_inputs=allowed_static_inputs,
            )
            if preflight is not None:
                checks.append(preflight)
            elif legacy_file and legacy_file in claim.spec.get("evidence", []):
                checks.append(
                    DoctorCheck(
                        "evidence_freshness",
                        "WARN",
                        f"{legacy_file} can predate this run. Compare with a fresh "
                        "template in a separate directory and migrate the producer "
                        "to REPROCERT_OUTPUT_DIR before relying on new measurements.",
                    )
                )
        except (ClaimError, OSError, ValueError) as exc:
            checks.append(DoctorCheck("claim", "FAIL", str(exc)))
    else:
        checks.append(
            DoctorCheck(
                "claim",
                "FAIL" if strict_outputs or allowed_static_inputs else "WARN",
                f"not found: {resolved_claim}; run 'reprocert init'",
            )
        )

    docker_required = require_docker or bool(claim is not None and "container" in claim.spec)
    docker = shutil.which("docker")
    if docker:
        available, detail = _docker_status(project_root)
        status = "PASS" if available else ("FAIL" if docker_required else "WARN")
        checks.append(DoctorCheck("docker", status, detail))
    elif docker_required:
        checks.append(
            DoctorCheck(
                "docker",
                "FAIL",
                "docker is required by the selected claim but was not found",
            )
        )
    else:
        checks.append(
            DoctorCheck(
                "docker",
                "INFO",
                "not installed; only required for container-profile claims",
            )
        )

    workflow = project_root / ".github" / "workflows" / "reprocert.yml"
    checks.append(
        DoctorCheck(
            "github_actions",
            "PASS" if workflow.is_file() else "INFO",
            str(workflow)
            if workflow.is_file()
            else "not configured; run 'reprocert init <profile> --github-actions'",
        )
    )

    status = "FAIL" if any(check.status == "FAIL" for check in checks) else "PASS"
    return {
        "status": status,
        "root": str(project_root),
        "checks": [
            {"name": check.name, "status": check.status, "detail": check.detail}
            for check in checks
        ],
    }


def _git_inside(root: Path) -> bool:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return completed.returncode == 0 and completed.stdout.strip() == "true"
    except (OSError, subprocess.SubprocessError):
        return False


def _docker_status(root: Path) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"docker check failed: {exc}"

    if completed.returncode == 0:
        return True, f"server {completed.stdout.strip() or 'available'}"
    detail = completed.stderr.strip() or completed.stdout.strip() or "docker daemon unavailable"
    return False, detail
