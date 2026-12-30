from __future__ import annotations

import json
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

from .certificate import seal_certificate
from .claim import OUTPUT_ARGUMENT, Claim, validate_claim
from .runner import run_claim


def run_pytest_adapter(
    *,
    working_directory: str | Path,
    pytest_args: list[str],
    junit_path: str = ".reprocert-pytest-junit.xml",
) -> tuple[dict[str, Any], Path]:
    workdir = Path(working_directory).resolve()
    if not workdir.is_dir():
        raise ValueError(f"pytest working directory does not exist: {workdir}")

    junit_rel = Path(junit_path)
    if junit_rel.is_absolute() or ".." in junit_rel.parts:
        raise ValueError("pytest JUnit path must stay inside the working directory")
    junit_path = junit_rel.as_posix()

    generated_claim = workdir / ".reprocert-pytest-claim.json"

    command = [
        sys.executable,
        "-m",
        "pytest",
        *pytest_args,
        "--junitxml",
        OUTPUT_ARGUMENT + junit_path,
    ]

    raw: dict[str, Any] = {
        "apiVersion": "reprocert.dev/v1",
        "kind": "ReproducibilityClaim",
        "metadata": {
            "id": "pytest-native",
            "title": "Pytest native quality gate",
            "generated_by": "reprocert pytest",
        },
        "spec": {
            "command": command,
            "accepted_exit_codes": [0, 1],
            "evidence": [{"output": junit_path}],
            "checks": [
                {
                    "id": "pytest-failures",
                    "source": {
                        "type": "junit",
                        "path": junit_path,
                        "metric": "failures",
                    },
                    "op": "eq",
                    "expected": 0,
                },
                {
                    "id": "pytest-errors",
                    "source": {
                        "type": "junit",
                        "path": junit_path,
                        "metric": "errors",
                    },
                    "op": "eq",
                    "expected": 0,
                },
            ],
        },
    }

    validate_claim(raw)
    # The adapter owns a generated regular file, never a link to another file.
    try:
        current = generated_claim.lstat()
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISREG(current.st_mode) or current.st_nlink != 1:
            raise ValueError("The generated pytest claim must be a private regular file.")
    with tempfile.TemporaryDirectory(dir=workdir) as staging:
        staged = Path(staging) / "claim.json"
        staged.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        staged.replace(generated_claim)

    certificate = run_claim(Claim(raw=raw, path=generated_claim))
    certificate.setdefault("metadata", {})["adapter"] = "pytest-native"
    seal_certificate(certificate)
    return certificate, generated_claim
