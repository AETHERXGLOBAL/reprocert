"""Run the actual Python snippets emitted for GitHub Actions, without a runner."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import yaml

from reprocert.init_project import initialize_project


def _run(step, tmp_path, **env):
    return subprocess.run(
        [sys.executable, "-c", step["run"]],
        cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": str(tmp_path / "output"), **env},
        capture_output=True,
        text=True,
        timeout=30,
    )


def _steps():
    return yaml.safe_load(Path("action.yml").read_text(encoding="utf-8"))["runs"]["steps"]


def test_action_does_not_reuse_a_passing_certificate_on_invalid_claim(tmp_path):
    execute = next(s for s in _steps() if s.get("id") == "result")
    initialize_project(tmp_path, profile="command")
    claim = tmp_path / "reprocert.yml"
    cert = tmp_path / "previous result.json"
    env = {"REPROCERT_CLAIM": str(claim), "REPROCERT_CERTIFICATE": str(cert)}
    first = _run(execute, tmp_path, **env)
    assert first.returncode == 0, first.stderr
    assert "verdict=PASS" in (tmp_path / "output").read_text()
    original = cert.read_bytes()
    (tmp_path / "output").unlink()
    claim.write_text("invalid", encoding="utf-8")
    second = _run(execute, tmp_path, **env)
    assert second.returncode != 0
    assert not (tmp_path / "output").exists()
    assert cert.read_bytes() == original


def test_failed_benchmark_preserves_its_report_and_still_fails(tmp_path):
    initialize_project(tmp_path, profile="benchmark", github_actions=True)
    path = tmp_path / ".github/workflows/reprocert.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["reprocert"]["steps"]
    select = next(s for s in steps if s.get("id") == "report")
    assert "!cancelled()" in select["if"]
    assert "!cancelled()" in steps[-1]["if"]
    assert "vars.REPROCERT_UPLOAD_EVIDENCE == 'true'" in steps[-1]["if"]
    assert steps[0]["with"]["persist-credentials"] is False
    assert "steps.report.outputs.path" in steps[-1]["with"]["path"]
    (tmp_path / "benchmark.py").write_text(
        "import os, json\nfrom pathlib import Path\n"
        "p = Path(os.environ['REPROCERT_OUTPUT_DIR']) / 'benchmark.json'\n"
        "p.write_text(json.dumps({'median_ms':1200}))\n", encoding="utf-8",
    )
    execute = next(s for s in _steps() if s.get("id") == "result")
    result = _run(execute, tmp_path, REPROCERT_CLAIM="reprocert.yml",
                  REPROCERT_CERTIFICATE="reprocert-certificate.json")
    assert result.returncode == 0, result.stderr
    cert = json.loads((tmp_path / "reprocert-certificate.json").read_text())
    assert cert["verdict"] == "FAIL"
    assert _run(_steps()[-1], tmp_path, REPROCERT_VERDICT="FAIL").returncode == 1
    assert _run(select, tmp_path, CURRENT_DIGEST="earlier").returncode != 0
    digest = cert["integrity"]["certificate_sha256"]
    selected = _run(select, tmp_path, CURRENT_DIGEST=digest)
    assert selected.returncode == 0, selected.stderr
    assert f"path={cert['evidence'][0]['path']}" in (tmp_path / "output").read_text()
    report = tmp_path / cert["evidence"][0]["path"]
    report.write_text("{}", encoding="utf-8")
    assert _run(select, tmp_path, CURRENT_DIGEST=digest).returncode != 0


def test_pytest_does_not_replace_an_aliased_generated_claim(tmp_path):
    from reprocert.cli import main

    existing = tmp_path / "data.txt"
    existing.write_bytes(b"retained")
    claim = tmp_path / ".reprocert-pytest-claim.json"
    claim.hardlink_to(existing)
    cert = tmp_path / "result.json"
    assert main(["pytest", "--workdir", str(tmp_path), "-o", str(cert)]) == 2
    assert claim.samefile(existing) and existing.read_bytes() == b"retained"
    assert not cert.exists()
