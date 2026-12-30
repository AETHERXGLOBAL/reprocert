"""Output declarations, isolation, and offline verification boundaries."""

from __future__ import annotations

import copy
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from reprocert.certificate import seal_certificate
from reprocert.claim import ClaimError, OUTPUT_ARGUMENT, load_claim, validate_claim
from reprocert.container import build_docker_command
from reprocert.init_project import initialize_project
from reprocert.runner import run_claim
from reprocert.verification import verify_certificate


def _benchmark(root: Path) -> dict:
    initialize_project(root, profile="benchmark")
    return load_claim(root / "reprocert.yml").raw


def _save(root: Path, raw: dict) -> Path:
    path = root / "claim.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_output_declarations_are_explicit_and_unambiguous(tmp_path: Path) -> None:
    raw = _benchmark(tmp_path)
    output = {"output": "benchmark.json"}
    for invalid in (
        "", ".", "..", "../old", "a/../b", "./name", "x//y", "/tmp/report",
        "C:old", "C:/old", "a\\b", "nul", "old.", "bad\x00", None, True, [],
    ):
        raw["spec"]["evidence"] = [{"output": invalid}]
        with pytest.raises(ClaimError):
            validate_claim(raw)
    for items in (
        [output, output], [output, {"output": "Benchmark.json"}],
        [output, "./benchmark.json"], [{"output": "x", "path": "y"}],
        [{"output": "other.json"}], [{"outputs": "x"}],
    ):
        raw["spec"]["evidence"] = items
        with pytest.raises(ClaimError):
            validate_claim(raw)
    raw["spec"]["evidence"] = [output]
    raw["spec"]["command"].append(OUTPUT_ARGUMENT + "undeclared")
    with pytest.raises(ClaimError):
        validate_claim(raw)
    raw["spec"]["command"].pop()
    raw["apiVersion"] = "reprocert.dev/v1alpha1"
    with pytest.raises(ClaimError):
        validate_claim(raw)


@pytest.mark.parametrize("profile", ["pytest", "benchmark"])
def test_original_v1_templates_refuse_a_prior_report(tmp_path: Path, profile: str) -> None:
    initialize_project(tmp_path, profile=profile)
    raw = load_claim(tmp_path / "reprocert.yml").raw
    spec = raw["spec"]
    name = spec["evidence"][0]["output"]
    spec["evidence"] = [name]
    if profile == "pytest":
        spec["command"][-1] = name
    path = _save(tmp_path, raw)
    old = tmp_path / name
    old.write_bytes(b"earlier report")
    cert = run_claim(load_claim(path))
    assert cert["verdict"] == "ERROR"
    assert cert["run"]["exit_code"] is None
    assert "Legacy scaffold" in cert["run"]["execution_error"]
    assert cert["evidence"] == cert["checks"] == []
    assert old.read_bytes() == b"earlier report"
    assert verify_certificate(cert, claim_path=path, evidence_root=tmp_path)["status"] == "PASS"


@pytest.mark.parametrize("version", ["reprocert.dev/v1", "reprocert.dev/v1alpha1"])
def test_string_evidence_can_still_describe_an_existing_input(tmp_path: Path, version: str) -> None:
    raw = _benchmark(tmp_path)
    raw["apiVersion"] = version
    raw["spec"]["evidence"] = ["benchmark.json"]
    raw["metadata"]["id"] = "inspect-supplied-result"
    (tmp_path / "benchmark.py").write_text("pass", encoding="utf-8")
    (tmp_path / "benchmark.json").write_bytes(b'{"median_ms": 100}')
    cert = run_claim(load_claim(_save(tmp_path, raw)))
    assert cert["verdict"] == "PASS"
    assert "output_directory" not in cert["run"]
    assert cert["evidence"][0]["path"] == "benchmark.json"


def test_parallel_outputs_and_static_inputs_in_a_subdirectory(tmp_path: Path) -> None:
    raw = _benchmark(tmp_path)
    work = tmp_path / "work space"
    work.mkdir()
    (work / "input.txt").write_bytes(b"500")
    name = "reports/measurement 1.json"
    spec = raw["spec"]
    spec["working_directory"] = work.name
    spec["evidence"] = ["input.txt", {"output": name}]
    spec["checks"][0]["source"]["path"] = name
    spec["checks"].append({
        "id": "input", "source": {"type": "text", "path": "input.txt"},
        "op": "eq", "expected": "500",
    })
    spec["command"] = [sys.executable, "-c", """
import os, sys
from pathlib import Path
target = Path(sys.argv[1])
assert target.resolve().is_relative_to(Path(os.environ["REPROCERT_OUTPUT_DIR"]))
target.parent.mkdir()
target.write_text('{"median_ms": ' + Path("input.txt").read_text() + '}')
""", OUTPUT_ARGUMENT + name]
    claim = load_claim(_save(tmp_path, raw))
    digest = claim.digest
    with ThreadPoolExecutor(max_workers=2) as pool:
        certs = list(pool.map(run_claim, [claim, claim]))
    assert claim.digest == digest
    assert len({cert["run"]["output_directory"] for cert in certs}) == 2
    for cert in certs:
        assert cert["verdict"] == "PASS"
        output = cert["run"]["output_directory"] + "/" + name
        assert cert["run"]["command"][-1] == output
        assert {e["path"] for e in cert["evidence"]} == {"input.txt", output}
        assert verify_certificate(cert, claim_path=claim.path, evidence_root=work)["status"] == "PASS"


@pytest.mark.parametrize("operation", [
    "target.hardlink_to(source)",
    "target.symlink_to(source)",
    "directory.rename('moved'); directory.symlink_to(Path.cwd(), target_is_directory=True)",
    "target.mkdir()",
])
def test_unsafe_outputs_are_never_observed(tmp_path: Path, operation: str) -> None:
    raw = _benchmark(tmp_path)
    prior = tmp_path / "benchmark.json"
    prior.write_bytes(b'{"median_ms": 123}')
    if "symlink" in operation:
        try:
            (tmp_path / "probe").symlink_to(prior)
        except OSError:
            pytest.skip("Symbolic links unavailable to this account")
    raw["spec"]["command"] = [sys.executable, "-c", """
from pathlib import Path
import os
directory = Path(os.environ["REPROCERT_OUTPUT_DIR"])
source = Path("benchmark.json").resolve()
target = directory / source.name
""" + operation]
    cert = run_claim(load_claim(_save(tmp_path, raw)))
    assert cert["verdict"] == "INCONCLUSIVE"
    assert cert["checks"][0]["observed"] is None
    assert cert["evidence"] == []
    assert prior.read_bytes() == b'{"median_ms": 123}'


def test_offline_verification_binds_declared_paths(tmp_path: Path) -> None:
    raw = _benchmark(tmp_path)
    (tmp_path / "benchmark.py").write_text(
        'from pathlib import Path\nimport os\n'
        '(Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json")'
        '.write_bytes(b\'{"median_ms": 12}\')\n', encoding="utf-8"
    )
    path = _save(tmp_path, raw)
    cert = run_claim(load_claim(path))
    assert cert["verdict"] == "PASS"
    output = tmp_path / cert["evidence"][0]["path"]
    prior = tmp_path / "benchmark.json"
    prior.write_bytes(output.read_bytes())
    for case in ("remove", "static", "source", "directory", "command"):
        changed = copy.deepcopy(cert)
        if case == "remove":
            changed["evidence"].clear()
        elif case == "static":
            changed["evidence"][0]["path"] = prior.name
        elif case == "source":
            changed["checks"][0]["source"]["path"] = prior.name
        elif case == "directory":
            changed["run"].pop("output_directory")
        else:
            changed["run"]["command"] = ["python", "elsewhere.py"]
        seal_certificate(changed)
        result = verify_certificate(changed, claim_path=path, evidence_root=tmp_path)
        assert result["status"] == "FAIL", case
    output.unlink()
    output.hardlink_to(prior)
    assert verify_certificate(cert, claim_path=path, evidence_root=tmp_path)["status"] == "FAIL"


@pytest.mark.skipif(not hasattr(os, "getuid"), reason="Docker profile requires POSIX")
def test_container_uses_the_mounted_output_path(tmp_path: Path) -> None:
    profile = {"image": "example.invalid/test@sha256:" + "a" * 64}
    command = build_docker_command(
        profile, tmp_path, ["tool"], output_directory="reprocert-run-fixture"
    )
    assert command[command.index("--env") + 1] == "REPROCERT_OUTPUT_DIR=/workspace/reprocert-run-fixture"
    assert "--read-only" in command
    assert command[-2:] == [profile["image"], "tool"]


def _deny_digest(path: Path) -> str:
    raise PermissionError("do not export host details")


@pytest.mark.parametrize(("exit_code", "expected"), [(0, "INCONCLUSIVE"), (19, "ERROR")])
def test_unreadable_result_preserves_native_error_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exit_code: int, expected: str,
) -> None:
    raw = _benchmark(tmp_path)
    (tmp_path / "benchmark.py").write_text(
        'import os\nfrom pathlib import Path\n'
        '(Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json")'
        '.write_text(\'{"median_ms": 1}\')\n'
        f'raise SystemExit({exit_code})\n',
        encoding="utf-8",
    )
    claim = load_claim(_save(tmp_path, raw))
    monkeypatch.setattr("reprocert.runner.sha256_file", _deny_digest)
    cert = run_claim(claim)
    assert cert["verdict"] == expected
    assert cert["evidence"] == []
    assert cert["diagnostics"] == [
        "evidence unreadable: " + cert["run"]["output_directory"] + "/benchmark.json"
    ]
    assert verify_certificate(cert, claim_path=claim.path, evidence_root=tmp_path)["status"] == "PASS"


def test_unreadable_evidence_fails_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = _benchmark(tmp_path)
    (tmp_path / "benchmark.py").write_text(
        'import os\nfrom pathlib import Path\n'
        '(Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json")'
        '.write_text(\'{"median_ms": 1}\')\n',
        encoding="utf-8",
    )
    claim = load_claim(_save(tmp_path, raw))
    cert = run_claim(claim)
    assert cert["verdict"] == "PASS"
    monkeypatch.setattr("reprocert.verification.sha256_file", _deny_digest)
    result = verify_certificate(cert, claim_path=claim.path, evidence_root=tmp_path)
    assert result["status"] == "FAIL"
    assert result["checks"][-1]["status"] == "FAIL"
