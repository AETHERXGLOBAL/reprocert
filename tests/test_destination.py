"""No certificate can overwrite its own claim, sources, or evidence."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from reprocert.cli import main


def _project(root: Path, *, mode: str = "static") -> tuple[Path, Path]:
    work = root / "working directory"
    work.mkdir()
    report = work / "report.json"
    report.write_bytes(b'{"value": 42}')
    command = "from pathlib import Path; Path('ran').touch()"
    if mode == "late-link":
        command += "; Path('alias.json').hardlink_to(Path('report.json'))"
    spec = {
        "working_directory": work.name,
        "command": [sys.executable, "-c", command],
        "checks": [{
            "id": "value",
            "source": {"type": "json", "path": report.name, "pointer": "/value"},
            "op": "eq", "expected": 42,
        }],
    }
    if mode != "check-only":
        spec["evidence"] = [{"output": report.name}] if mode == "output" else [report.name]
    if mode == "evidence-only":
        spec["checks"] = [{"id": "exit", "source": {"type": "exit_code"}, "op": "eq", "expected": 0}]
    claim = root / "claim.json"
    claim.write_text(json.dumps({
        "apiVersion": "reprocert.dev/v1", "kind": "ReproducibilityClaim",
        "metadata": {"id": "custom-report"}, "spec": spec,
    }), encoding="utf-8")
    return claim, report


@pytest.mark.parametrize(
    "mode", ["claim", "static", "check-only", "evidence-only", "output", "hardlink", "symlink"]
)
def test_cli_rejects_collisions_before_execution(tmp_path: Path, mode: str, capsys) -> None:
    claim, report = _project(tmp_path, mode=mode)
    destination = claim if mode == "claim" else report
    if mode == "hardlink":
        destination = tmp_path / "outside.json"
        destination.hardlink_to(report)
    if mode == "symlink":
        destination = tmp_path / "outside.json"
        try:
            destination.symlink_to(report)
        except OSError:
            pytest.skip("Symbolic links unavailable to this account")
    before = (claim.read_bytes(), report.read_bytes())
    argv = ["run", str(claim), "-o", str(destination), "--json"]
    if mode == "static":
        argv.extend(["--strict-outputs", "--allow-static-input", report.name])
    assert main(argv) == 2
    captured = capsys.readouterr()
    assert not captured.out and "certificate destination" in captured.err
    assert not (report.parent / "ran").exists()
    assert before == (claim.read_bytes(), report.read_bytes())


def test_missing_report_stays_absent_and_separate_path_is_allowed(tmp_path: Path) -> None:
    claim, report = _project(tmp_path)
    original = report.read_bytes()
    report.unlink()
    for target in (report, report / "cert.json"):
        assert main(["run", str(claim), "-o", str(target)]) == 2
        assert not report.exists() and not (report.parent / "ran").exists()
    report.write_bytes(original)
    # Same basename outside the claim's working directory is a distinct file.
    cert = tmp_path / report.name
    assert main(["run", str(claim), "-o", str(cert)]) == 0
    assert json.loads(cert.read_bytes())["verdict"] == "PASS"
    assert report.read_bytes() == original


@pytest.mark.parametrize("mode", ["static", "check-only", "late-link"])
def test_staged_action_protects_final_destination(tmp_path: Path, mode: str) -> None:
    claim, report = _project(tmp_path, mode=mode)
    original = report.read_bytes()
    destination = report if mode != "late-link" else report.parent / "alias.json"
    outputs = tmp_path / "outputs"
    steps = yaml.safe_load(Path("action.yml").read_text(encoding="utf-8"))["runs"]["steps"]
    execute = next(step for step in steps if step.get("id") == "result")
    result = subprocess.run(
        [sys.executable, "-c", execute["run"]], cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": str(outputs), "REPROCERT_CLAIM": claim.name,
             "REPROCERT_CERTIFICATE": str(destination.relative_to(tmp_path))},
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 2, result.stderr
    assert "certificate destination" in result.stderr and not outputs.exists()
    assert (report.parent / "ran").exists() == (mode == "late-link")
    assert report.read_bytes() == destination.read_bytes() == original


def test_cli_rechecks_alias_created_during_execution(tmp_path: Path) -> None:
    claim, report = _project(tmp_path, mode="late-link")
    original = report.read_bytes()
    assert main(["run", str(claim), "-o", str(report.parent / "alias.json")]) == 2
    assert (report.parent / "ran").exists()
    assert report.read_bytes() == original


@pytest.mark.parametrize("name", [".reprocert-pytest-claim.json", "report.xml"])
def test_pytest_rejects_overlapping_paths_before_generating_files(tmp_path: Path, name: str) -> None:
    target = tmp_path / name
    target.write_bytes(b"original")
    assert main(["pytest", "--workdir", str(tmp_path), "--junit", "report.xml",
                 "-o", str(target)]) == 2
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"original"
