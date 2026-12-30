"""Replay the v1.1.0 pytest intake check. Write the run record to stdout."""
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
import reprocert
import yaml

COMMIT = "e308e98bd07e577870f78ee968205047ad256516"
TREE = "a92bfc74288b2fecd49977c5cdcfb7e3d5bd7e2f"
CERT = "pytest-certificate.json"
VERIFY = ["verify", CERT, "--claim", ".reprocert-pytest-claim.json", "--evidence-root", "."]


def git_object(kind, data):
    header = f"{kind} {len(data)}\0".encode()
    return hashlib.sha1(header + data, usedforsecurity=False).digest()


def main():
    package = Path(reprocert.__file__).resolve().parent
    modules = sorted(package.glob("*.py"))
    entries = b"".join(b"100644 " + f.name.encode() + b"\0" + git_object("blob", f.read_bytes())
                       for f in modules)
    tree = git_object("tree", entries).hex()
    if tree != TREE or len(modules) != 19:
        raise SystemExit("Expected the 19 Python files from the v1.1.0 source tree.")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(package.parent), env.get("PYTHONPATH"))))
    env.pop("PYTEST_ADDOPTS", None)
    record = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Internal synthetic source check",
        "source": {"tag": "v1.1.0", "commit": COMMIT, "src/reprocert": tree,
                   "matched_python_files": len(modules)},
        "environment": {"os": platform.system(), "arch": platform.machine(),
                        "python": platform.python_version(), "pytest": pytest.__version__,
                        "PyYAML": yaml.__version__, "pytest_plugin_autoload": False},
        "commands": [], "cases": [], "checks": {},
    }

    def run(label, args, code, marker):
        proc = subprocess.run([sys.executable, "-m", "reprocert", *args], cwd=work,
                              env=env, capture_output=True, text=True, timeout=60)
        record["commands"].append({
            "step": label, "argv": ["python", "-m", "reprocert", *args],
            "expected_exit": code, "exit": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr,
        })
        record["checks"][label] = proc.returncode == code and marker in proc.stdout.splitlines()
        return proc.stdout

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        run("version", ["--version"], 0, "reprocert 1.1.0")
        for label, value, verdict, code in [("passing", True, "PASS", 0), ("failing", False, "FAIL", 1)]:
            fixture = f"def test_behavior():\n    assert {value}\n"
            (work / "test_demo.py").write_text(fixture, encoding="utf-8")
            run(label, ["pytest", "--workdir", ".", "--output", CERT, "--", "-q"],
                code, f"ReproCert verdict: {verdict}")
            data = json.loads((work / CERT).read_bytes())
            evidence, = data["evidence"]
            rel = evidence["path"]
            path = (work / rel).resolve()
            if not path.is_relative_to(work.resolve()) or path.is_symlink():
                raise SystemExit("Unexpected evidence location.")
            original = path.read_bytes()
            before = hashlib.sha256(original).hexdigest()
            record["checks"][label + "_certificate"] = (
                data["verdict"] == verdict and data["run"]["exit_code"] == code
                and evidence["sha256"] == before and rel.startswith("reprocert-run-")
                and rel.endswith("/.reprocert-pytest-junit.xml")
            )
            run(label + "_verify", VERIFY, 0, "Certificate verification: PASS")
            path.write_bytes(original + b"\n")
            changed = run(label + "_changed_xml", VERIFY, 1, "Certificate verification: FAIL")
            record["checks"][label + "_cause"] = [
                line for line in changed.splitlines() if line.startswith("- FAIL:")
            ] == ["- FAIL: evidence:" + rel]
            record["cases"].append({
                "fixture": fixture, "pytest_exit": data["run"]["exit_code"],
                "verdict": data["verdict"], "junit": rel, "original_sha256": before,
                "appended_lf_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            })
    record["checks"]["distinct_outputs"] = len({case["junit"] for case in record["cases"]}) == 2
    ok = all(record["checks"].values())
    record["status"] = "PASS" if ok else "FAIL"
    record["finished_utc"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(record, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
