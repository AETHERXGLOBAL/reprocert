"""Exercise the opt-in CLI guard independently of the generated profile IDs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from reprocert.cli import main


def _save(root: Path, spec: dict, *, version: str = "v1") -> Path:
    claim = root / "custom.json"
    claim.write_text(
        json.dumps({
            "apiVersion": f"reprocert.dev/{version}",
            "kind": "ReproducibilityClaim",
            "metadata": {"id": "local-ci"},
            "spec": spec,
        }),
        encoding="utf-8",
    )
    return claim


@pytest.mark.parametrize("kind", ["json", "junit"])
def test_renamed_reports_cannot_satisfy_strict_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str,
) -> None:
    name = "custom report.data"
    report = tmp_path / name
    source = {"type": kind, "path": name}
    if kind == "json":
        report.write_bytes(b'{"median_ms":500}')
        source["pointer"] = "/median_ms"
    else:
        report.write_bytes(b'<testsuite tests="1" failures="0" errors="0"/>')
        source["metric"] = "failures"
    claim = _save(tmp_path, {
        "command": [sys.executable, "-c", "from pathlib import Path; Path('ran').touch()"],
        "evidence": [name],
        "checks": [{
            "id": "metric", "source": source, "op": "lt",
            "expected": 1000 if kind == "json" else 1,
        }],
    })
    cert = tmp_path / "cert.json"
    argv = ["run", str(claim), "-o", str(cert)]
    # A static claim can still inspect supplied data by default.
    assert main(argv) == 0
    assert json.loads(cert.read_bytes())["verdict"] == "PASS"
    (tmp_path / "ran").unlink()
    previous = {p: p.read_bytes() for p in (report, claim, cert)}
    capsys.readouterr()

    doctor = [
        "doctor", "--root", str(tmp_path), "--claim", claim.name, "--strict-outputs", "--json"
    ]
    assert main(doctor) == 1
    checks = json.loads(capsys.readouterr().out)["checks"]
    (issue,) = [item for item in checks if item["name"] == "evidence_freshness"]
    assert issue["status"] == "FAIL" and name in issue["detail"]
    assert main([*argv, "--strict-outputs"]) == 2
    refusal = capsys.readouterr()
    assert not refusal.out and "REPROCERT_OUTPUT_DIR" in refusal.err
    assert not (tmp_path / "ran").exists()
    assert all(p.read_bytes() == before for p, before in previous.items())

    # Classification cannot depend on a race-prone file existence test.
    report.unlink()
    assert main([*argv, "--strict-outputs"]) == 2
    assert not (tmp_path / "ran").exists()


def test_strict_requires_exact_declared_inputs_and_covers_check_only_paths(tmp_path: Path) -> None:
    source = {"type": "text", "path": "input.txt"}
    spec = {
        "command": [sys.executable, "-c", "pass"],
        "checks": [{"id": "value", "source": source, "op": "eq", "expected": "ok"}],
    }
    for filename in ("input.txt", "extra.txt"):
        (tmp_path / filename).write_bytes(b"ok")
    claim = _save(tmp_path, spec, version="v1alpha1")
    cert = tmp_path / "cert.json"
    run = ["run", str(claim), "-o", str(cert)]
    strict = [*run, "--strict-outputs"]
    allow = ["--allow-static-input", "input.txt"]
    assert main(strict) == 2
    assert main([*strict, *allow]) == 2  # Source only, absent from evidence.
    spec["evidence"] = ["input.txt", "extra.txt"]
    _save(tmp_path, spec, version="v1alpha1")
    assert main([*run, *allow]) == 2  # No implicit change of defaults.
    assert main([*strict, *allow]) == 2  # Extra evidence without a file check.
    for wrong in ("*.txt", "./extra.txt", "EXTRA.txt", "other.txt"):
        assert main([*strict, *allow, "--allow-static-input", wrong]) == 2
    assert not cert.exists()
    assert main([*strict, *allow, "--allow-static-input", "extra.txt"]) == 0


def test_strict_mixed_claim_preserves_the_runtime_verdict(tmp_path: Path) -> None:
    (tmp_path / "input.txt").write_bytes(b"ok")
    (tmp_path / "result.txt").write_bytes(b"old")
    claim = _save(tmp_path, {
        "command": [sys.executable, "produce.py"],
        "evidence": ["input.txt", {"output": "result.txt"}],
        "checks": [{"id": "value", "source": {"type": "text", "path": "result.txt"},
                    "op": "eq", "expected": "ok"}],
    })
    cert = tmp_path / "current.json"
    options = ["--strict-outputs", "--allow-static-input", "input.txt"]
    run = ["run", str(claim), "-o", str(cert), *options]
    assert main(["doctor", "--root", str(tmp_path), "--claim", claim.name, *options]) == 0
    assert main([*run, "--allow-static-input", "result.txt"]) == 2
    assert not cert.exists()
    producer = tmp_path / "produce.py"
    producer.write_text("pass", encoding="utf-8")
    assert main(run) == 3
    assert json.loads(cert.read_bytes())["verdict"] == "INCONCLUSIVE"
    producer.write_text(
        'import os\nfrom pathlib import Path\n'
        'target = Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "result.txt"\n'
        'target.write_bytes(Path("input.txt").read_bytes())\n', encoding="utf-8"
    )
    assert main(run) == 0
    assert main(["verify", str(cert), "--claim", str(claim), "--evidence-root", str(tmp_path)]) == 0
    assert (tmp_path / "result.txt").read_bytes() == b"old"


def test_strict_doctor_needs_a_claim_but_stdout_needs_no_files(tmp_path: Path) -> None:
    doctor = ["doctor", "--root", str(tmp_path)]
    assert main(doctor) == 0
    assert main([*doctor, "--strict-outputs"]) == 1
    assert main(["init", "command", "--target", str(tmp_path)]) == 0
    assert main([*doctor, "--strict-outputs"]) == 0
    assert main([*doctor, "--allow-static-input", "unknown"]) == 1
    assert main(["run", str(tmp_path / "reprocert.yml"), "--strict-outputs",
                 "-o", str(tmp_path / "cert.json")]) == 0
