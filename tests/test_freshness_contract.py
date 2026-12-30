"""CLI regressions for output-producing profiles and their migration boundary."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from reprocert.certificate import seal_certificate
from reprocert.cli import main
from reprocert.doctor import run_doctor


def _verify(cert: Path, claim: Path) -> int:
    return main(
        ["verify", str(cert), "--claim", str(claim), "--evidence-root", str(claim.parent)]
    )


def _install_benchmark(tmp_path: Path) -> Path:
    assert main(["init", "benchmark", "--target", str(tmp_path)]) == 0
    claim = tmp_path / "reprocert.yml"
    (tmp_path / "benchmark.py").write_text(
        """import json
import os
from pathlib import Path

mode = Path("mode.txt").read_text()
if mode == "error":
    raise SystemExit(1)
if mode != "skip":
    directory = Path(os.environ.get("REPROCERT_OUTPUT_DIR", Path.cwd()))
    assert directory.is_absolute()
    (directory / "benchmark.json").write_text(json.dumps({"median_ms": int(mode)}))
""",
        encoding="utf-8",
    )
    return claim


def test_benchmark_replays_never_reuse_a_prior_measurement(tmp_path: Path) -> None:
    claim = _install_benchmark(tmp_path)
    stale = tmp_path / "benchmark.json"
    cases = [
        ("clean-skip", "skip", 3, "INCONCLUSIVE"),
        ("fresh", "500", 0, "PASS"),
        ("reuse-skip", "skip", 3, "INCONCLUSIVE"),
        ("same-bytes", "500", 0, "PASS"),
        ("over-limit", "1200", 1, "FAIL"),
        ("process-error", "error", 4, "ERROR"),
    ]
    results = {}
    for label, mode, code, verdict in cases:
        if label == "reuse-skip":
            stale.write_bytes(b'{"median_ms": 500}')
        cert = tmp_path / f"{label}.json"
        (tmp_path / "mode.txt").write_text(mode, encoding="utf-8")
        assert main(["run", str(claim), "-o", str(cert)]) == code, label
        result = json.loads(cert.read_text(encoding="utf-8"))
        assert result["verdict"] == verdict, label
        assert _verify(cert, claim) == 0, label
        results[label] = result

    directories = set()
    outputs = {}
    for label, mode, _, _ in cases:
        result = results[label]
        directory = Path(result["run"]["output_directory"])
        assert not directory.is_absolute()
        assert len(directory.parts) == 1 and directory.name != ".."
        assert directory not in directories
        directories.add(directory)
        if mode == "skip":
            assert result["checks"][0]["status"] == "INCONCLUSIVE"
            assert result["checks"][0]["observed"] is None
            assert result["evidence"] == []
        elif mode == "error":
            assert result["checks"] == []
            assert result["evidence"] == []
        else:
            (record,) = result["evidence"]
            assert Path(record["path"]) == directory / "benchmark.json"
            assert result["checks"][0]["source"]["path"] == record["path"]
            assert result["checks"][0]["observed"] == int(mode)
            outputs[label] = tmp_path / record["path"]
    assert stale.read_bytes() == outputs["fresh"].read_bytes()
    assert outputs["fresh"].read_bytes() == outputs["same-bytes"].read_bytes()
    outputs["fresh"].write_text("{}", encoding="utf-8")
    assert _verify(tmp_path / "fresh.json", claim) == 1
    assert _verify(tmp_path / "same-bytes.json", claim) == 0


def test_verify_rejects_incomplete_or_malformed_resealed_records(tmp_path: Path) -> None:
    claim = _install_benchmark(tmp_path)
    (tmp_path / "mode.txt").write_text("500", encoding="utf-8")
    cert = tmp_path / "cert.json"
    assert main(["run", str(claim), "-o", str(cert)]) == 0
    assert _verify(cert, claim) == 0
    original = cert.read_text(encoding="utf-8")
    for key in ("checks", "run", "verdict", "evidence", "claim"):
        changed = json.loads(original)
        del changed[key]
        cert.write_text(json.dumps(seal_certificate(changed)), encoding="utf-8")
        assert _verify(cert, claim) == 1, key
    for key in ("checks", "evidence"):
        changed = json.loads(original)
        changed[key] = [None]
        cert.write_text(json.dumps(seal_certificate(changed)), encoding="utf-8")
        assert _verify(cert, claim) == 1, key


def test_pytest_accepted_exit_without_new_junit_is_inconclusive(tmp_path: Path) -> None:
    # A local stand-in for a pytest process that exits before writing XML.
    (tmp_path / "pytest.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    assert main(["init", "pytest", "--target", str(tmp_path)]) == 0
    cases = [
        ("reprocert-junit.xml", "reprocert.yml", ["run", str(tmp_path / "reprocert.yml")]),
        (
            ".reprocert-pytest-junit.xml",
            ".reprocert-pytest-claim.json",
            ["pytest", "--workdir", str(tmp_path)],
        ),
    ]
    for basename, claim, argv in cases:
        report = tmp_path / basename
        old = b'<testsuite tests="1" errors="0" failures="0"><testcase name="old"/></testsuite>'
        report.write_bytes(old)
        cert = tmp_path / f"{basename}.json"
        assert main([*argv, "-o", str(cert)]) == 3
        result = json.loads(cert.read_text(encoding="utf-8"))
        assert result["run"]["exit_code"] == 1
        assert result["verdict"] == "INCONCLUSIVE"
        statuses = [check["status"] for check in result["checks"]]
        assert statuses == ["INCONCLUSIVE", "INCONCLUSIVE"]
        assert result["evidence"] == []
        assert report.read_bytes() == old
        assert _verify(cert, tmp_path / claim) == 0


def test_doctor_warns_for_legacy_scaffolds_without_rewriting_them(tmp_path: Path) -> None:
    for profile, name in [("benchmark", "benchmark.json"), ("pytest", "reprocert-junit.xml")]:
        root = tmp_path / profile
        root.mkdir()
        assert main(["init", profile, "--target", str(root)]) == 0
        claim = root / "reprocert.yml"
        raw = yaml.safe_load(claim.read_text(encoding="utf-8"))
        assert raw["spec"]["evidence"] == [{"output": name}]
        assert not any(c["name"] == "evidence_freshness" for c in run_doctor(root)["checks"])

        # Recreate the released profile's static path and original pytest argv.
        raw["spec"]["evidence"] = [name]
        if profile == "pytest":
            raw["spec"]["command"][-1] = name
        original = yaml.safe_dump(raw).encode("utf-8")
        claim.write_bytes(original)
        report = run_doctor(root)
        assert report["status"] == "PASS"
        (warning,) = [c for c in report["checks"] if c["name"] == "evidence_freshness"]
        assert warning["status"] == "WARN"
        assert claim.read_bytes() == original
