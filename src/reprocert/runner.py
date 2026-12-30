from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .certificate import CERT_API_VERSION, CERT_KIND, seal_certificate
from .claim import Claim
from .container import (
    build_docker_command,
    docker_engine_metadata,
    validate_container_profile,
)
from .environment import capture_environment
from .junit import read_junit_metrics
from .outputs import OUTPUT_PREFIX, bind_command, bind_source, output_file, output_names
from .util import json_pointer, sha256_bytes, sha256_file


class EvidenceResolutionError(RuntimeError):
    pass


# Canonical claim identities emitted by unmodified v1.0.0 init profiles.
# Do not infer output semantics from names shared by user-authored claims.
_LEGACY_SCAFFOLDS = {
    "4bb2ab3b3c1ef81865839260e6e9b42f2c3f7347217a3cb2da5775e1e34805d1": "benchmark.json",
    "a64e9f87b8b50270f2451aa6d2f13608eaefbb8ecdb5a0680c3c62d186e0da31": "reprocert-junit.xml",
}


def run_claim(claim: Claim) -> dict[str, Any]:
    spec = claim.spec
    claim_digest = claim.digest
    base_dir = claim.path.parent
    working_dir = _safe_join(base_dir, str(spec.get("working_directory", ".")))
    if not working_dir.exists() or not working_dir.is_dir():
        raise EvidenceResolutionError(f"Working directory does not exist: {working_dir}")

    command = list(spec["command"])
    accepted_exit_codes = _accepted_exit_codes(spec)
    timeout = int(spec.get("timeout_seconds", 300))

    directory = None
    environment = None
    paths: dict[str, str] = {}
    output_stats: dict[str, os.stat_result] = {}
    if names := output_names(spec):
        directory = Path(tempfile.mkdtemp(prefix=OUTPUT_PREFIX, dir=working_dir))
        original = directory.lstat()
        paths = {name: f"{directory.name}/{name}" for name in names}
        output_stats = dict.fromkeys(paths.values(), original)
        command = bind_command(command, directory.name)
        if "container" not in spec:
            environment = {**os.environ, "REPROCERT_OUTPUT_DIR": str(directory)}

    container_profile: dict[str, Any] | None = None
    execution_command = command
    container_engine: dict[str, Any] | None = None
    if "container" in spec:
        container_profile = validate_container_profile(spec["container"])
        execution_command = build_docker_command(
            container_profile,
            working_dir,
            command,
            output_directory=directory.name if directory else None,
        )
        container_engine = docker_engine_metadata()

    started = datetime.now(timezone.utc)
    start_perf = time.perf_counter()

    stdout = ""
    stderr = ""
    exit_code: int | None = None
    timed_out = False
    execution_error: str | None = None

    blocked = False
    try:
        legacy = _LEGACY_SCAFFOLDS.get(claim_digest)
        if legacy:
            blocked = True
            try:
                (working_dir / legacy).lstat()
            except FileNotFoundError:
                blocked = False
            else:
                raise OSError(
                    f"Legacy scaffold already has {legacy!r}. "
                    "Migrate to an output declaration or run in a clean workspace."
                )
        completed = subprocess.run(
            execution_command,
            cwd=working_dir,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            env=environment,
        )
        stdout = completed.stdout
        stderr = completed.stderr
        exit_code = completed.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = _to_text(exc.stdout)
        stderr = _to_text(exc.stderr)
        execution_error = f"Command timed out after {timeout}s"
    except OSError as exc:
        execution_error = f"Command could not start: {exc}"

    duration_ms = round((time.perf_counter() - start_perf) * 1000, 3)
    ended = datetime.now(timezone.utc)

    check_results: list[dict[str, Any]] = []
    resolution_errors: list[str] = []
    if execution_error is None and exit_code in accepted_exit_codes:
        for check in spec["checks"]:
            source = bind_source(check["source"], paths)
            try:
                observed = _resolve_source(
                    source,
                    working_dir,
                    stdout,
                    stderr,
                    exit_code,
                    output_stats,
                )
                passed, reason = _evaluate(check, observed)
                check_results.append(
                    {
                        "id": check["id"],
                        "source": source,
                        "op": check["op"],
                        "expected": check["expected"],
                        "abs_tolerance": check.get("abs_tolerance"),
                        "observed": observed,
                        "status": "PASS" if passed else "FAIL",
                        "reason": reason,
                    }
                )
            except Exception as exc:
                resolution_errors.append(f"{check['id']}: {exc}")
                check_results.append(
                    {
                        "id": check["id"],
                        "source": source,
                        "op": check["op"],
                        "expected": check["expected"],
                        "abs_tolerance": check.get("abs_tolerance"),
                        "observed": None,
                        "status": "INCONCLUSIVE",
                        "reason": str(exc),
                    }
                )

    evidence_records = []
    if not blocked:
        evidence_records, evidence_errors = _collect_evidence(
            [
                item if isinstance(item, str) else paths[item["output"]]
                for item in spec.get("evidence", [])
            ],
            working_dir,
            output_stats,
        )
        resolution_errors.extend(evidence_errors)

    if (
        execution_error is not None
        or timed_out
        or exit_code not in accepted_exit_codes
    ):
        verdict = "ERROR"
    elif resolution_errors or any(
        check["status"] == "INCONCLUSIVE" for check in check_results
    ):
        verdict = "INCONCLUSIVE"
    elif any(check["status"] == "FAIL" for check in check_results):
        verdict = "FAIL"
    else:
        verdict = "PASS"

    run_record: dict[str, Any] = {
        "command": command,
        "working_directory": str(spec.get("working_directory", ".")),
        "timeout_seconds": timeout,
        "accepted_exit_codes": accepted_exit_codes,
        "started_at": started.isoformat(),
        "ended_at": ended.isoformat(),
        "duration_ms": duration_ms,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "execution_error": execution_error,
        "stdout_sha256": sha256_bytes(stdout.encode("utf-8")),
        "stderr_sha256": sha256_bytes(stderr.encode("utf-8")),
        "stdout_excerpt": _excerpt(stdout),
        "stderr_excerpt": _excerpt(stderr),
    }
    if directory:
        run_record["output_directory"] = directory.name
    if len(accepted_exit_codes) == 1:
        run_record["expected_exit_code"] = accepted_exit_codes[0]
    if container_profile is not None:
        run_record["container"] = {
            **container_profile,
            "engine_metadata": container_engine,
        }

    certificate: dict[str, Any] = {
        "apiVersion": CERT_API_VERSION,
        "kind": CERT_KIND,
        "metadata": {
            "claim_id": claim.claim_id,
            "title": claim.title,
            "generated_at": ended.isoformat(),
            "tool": "aetherx-reprocert",
            "tool_version": __version__,
        },
        "claim": {"path": claim.path.name, "sha256": claim_digest},
        "run": run_record,
        "environment": capture_environment(working_dir),
        "checks": check_results,
        "evidence": evidence_records,
        "diagnostics": resolution_errors,
        "verdict": verdict,
    }
    return seal_certificate(certificate)


def _accepted_exit_codes(spec: dict[str, Any]) -> list[int]:
    if "accepted_exit_codes" in spec:
        return list(spec["accepted_exit_codes"])
    return [int(spec.get("expected_exit_code", 0))]


def _safe_join(base: Path, rel: str) -> Path:
    candidate = (base / rel).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError as exc:
        raise EvidenceResolutionError(
            f"Path escapes claim directory: {rel!r}"
        ) from exc
    return candidate


def _resolve_source(
    source: dict[str, Any],
    working_dir: Path,
    stdout: str,
    stderr: str,
    exit_code: int | None,
    output_stats: dict[str, os.stat_result],
) -> Any:
    source_type = source["type"]
    if source_type == "stdout":
        return stdout
    if source_type == "stderr":
        return stderr
    if source_type == "exit_code":
        return exit_code

    path = _evidence_path(working_dir, source["path"], output_stats)
    if not path.is_file():
        raise EvidenceResolutionError(
            f"Required source file not found: {source['path']}"
        )
    if source_type == "text":
        return path.read_text(encoding="utf-8")
    if source_type == "json":
        document = json.loads(path.read_text(encoding="utf-8"))
        return json_pointer(document, source.get("pointer", ""))
    if source_type == "file_sha256":
        return sha256_file(path)
    if source_type == "file_size":
        return path.stat().st_size
    if source_type == "junit":
        metrics = read_junit_metrics(path)
        return metrics[source["metric"]]
    raise EvidenceResolutionError(f"Unsupported source type: {source_type}")


def _evaluate(check: dict[str, Any], observed: Any) -> tuple[bool, str]:
    expected = check["expected"]
    op = check["op"]
    try:
        if op == "eq":
            passed = observed == expected
        elif op == "ne":
            passed = observed != expected
        elif op == "lt":
            passed = observed < expected
        elif op == "le":
            passed = observed <= expected
        elif op == "gt":
            passed = observed > expected
        elif op == "ge":
            passed = observed >= expected
        elif op == "approx":
            passed = abs(float(observed) - float(expected)) <= float(
                check["abs_tolerance"]
            )
        elif op == "contains":
            passed = expected in observed
        else:
            raise ValueError(f"Unsupported operator: {op}")
    except (TypeError, ValueError) as exc:
        raise EvidenceResolutionError(f"Cannot evaluate {op}: {exc}") from exc
    return bool(passed), f"observed {observed!r} {op} expected {expected!r}"


def _evidence_path(
    working_dir: Path, rel: str, output_stats: dict[str, os.stat_result]
) -> Path:
    if rel not in output_stats:
        return _safe_join(working_dir, rel)
    try:
        return output_file(working_dir, rel, output_stats[rel])
    except (OSError, ValueError) as exc:
        detail = "file not found" if isinstance(exc, FileNotFoundError) else str(exc)
        raise EvidenceResolutionError(
            f"Required run output unavailable ({detail}). "
            f"Write {rel.split('/', 1)[1]!r} under REPROCERT_OUTPUT_DIR."
        ) from exc


def _collect_evidence(
    paths: list[str],
    working_dir: Path,
    output_stats: dict[str, os.stat_result],
) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for rel in paths:
        try:
            path = _evidence_path(working_dir, rel, output_stats)
            if not path.is_file():
                errors.append(f"evidence missing: {rel}")
                continue
            digest = sha256_file(path)
            size = path.stat().st_size
        except EvidenceResolutionError as exc:
            errors.append(str(exc))
            continue
        except OSError:
            errors.append(f"evidence unreadable: {rel}")
            continue
        records.append({"path": rel, "sha256": digest, "size": size})
    records.sort(key=lambda item: item["path"])
    return records, errors


def _excerpt(text: str, limit: int = 4096) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n…<truncated>"


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)
