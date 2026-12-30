from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class InitError(ValueError):
    pass


@dataclass(frozen=True)
class InitResult:
    profile: str
    created: tuple[str, ...]


def detect_profile(target: Path) -> str:
    if (target / "pytest.ini").exists() or (target / "conftest.py").exists():
        return "pytest"

    for name in ("pyproject.toml", "setup.cfg", "tox.ini"):
        path = target / name
        if path.is_file():
            try:
                if "pytest" in path.read_text(encoding="utf-8").lower():
                    return "pytest"
            except OSError:
                pass
    return "command"


def initialize_project(
    target: str | Path,
    *,
    profile: str | None = None,
    github_actions: bool = False,
    force: bool = False,
) -> InitResult:
    root = Path(target).resolve()
    if not root.exists() or not root.is_dir():
        raise InitError(f"Target directory does not exist: {root}")

    selected = profile or detect_profile(root)
    if selected not in {"pytest", "command", "benchmark"}:
        raise InitError(f"Unsupported init profile: {selected}")

    files: dict[Path, str] = {
        root / "reprocert.yml": _claim_template(selected),
        root / ".reprocert" / "README.md": _local_readme(selected),
    }
    if github_actions:
        files[root / ".github" / "workflows" / "reprocert.yml"] = _workflow_template(selected)

    conflicts = [path for path in files if path.exists() and not force]
    if conflicts:
        names = ", ".join(str(path.relative_to(root)) for path in conflicts)
        raise InitError(
            "Refusing to overwrite existing files: "
            f"{names}. Re-run with --force to replace them."
        )

    created: list[str] = []
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        created.append(str(path.relative_to(root)))

    return InitResult(profile=selected, created=tuple(created))


def _claim_template(profile: str) -> str:
    if profile == "pytest":
        return """apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: pytest-quality-gate
  title: Pytest suite completes without failures or errors
spec:
  command:
    - python
    - -m
    - pytest
    - -q
    - --junitxml
    - "${REPROCERT_OUTPUT_DIR}/reprocert-junit.xml"
  accepted_exit_codes: [0, 1]
  evidence:
    - output: reprocert-junit.xml
  checks:
    - id: pytest-failures
      source:
        type: junit
        path: reprocert-junit.xml
        metric: failures
      op: eq
      expected: 0
    - id: pytest-errors
      source:
        type: junit
        path: reprocert-junit.xml
        metric: errors
      op: eq
      expected: 0
"""

    if profile == "benchmark":
        return """apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: benchmark-threshold
  title: Benchmark median remains below the declared threshold
spec:
  command:
    - python
    - benchmark.py
  # Write benchmark.json under os.environ["REPROCERT_OUTPUT_DIR"].
  evidence:
    - output: benchmark.json
  checks:
    - id: median-threshold
      source:
        type: json
        path: benchmark.json
        pointer: /median_ms
      op: lt
      expected: 1000
"""

    return """apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: command-evidence
  title: Command emits the declared success marker
spec:
  command:
    - python
    - -c
    - "print('REPROCERT_OK')"
  checks:
    - id: success-marker
      source:
        type: stdout
      op: contains
      expected: REPROCERT_OK
"""


def _local_readme(profile: str) -> str:
    instructions = ""
    if profile == "benchmark":
        instructions = """
In benchmark.py, write the measured value to this run's directory.
Keep reading project files from the usual working directory.

    import json
    import os
    from pathlib import Path

    result = Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json"
    result.write_text(json.dumps({"median_ms": median_ms}), encoding="utf-8")

Use your own measured median_ms. A benchmark.json in the project root
cannot satisfy this claim. A skipped measurement should leave no output.
"""
    if profile in {"benchmark", "pytest"}:
        instructions += """
Each invocation keeps evidence under a new reprocert-run-* directory.
Keep the exact evidence paths listed in the certificate for later verification.
Exclude these directories from version control and review files before sharing.
This claim requires a runner that supports output declarations.
"""
    return f"""# ReproCert project configuration

Profile: {profile}
{instructions}
Run locally:

    reprocert doctor
    reprocert run reprocert.yml -o reprocert-certificate.json
    reprocert verify reprocert-certificate.json --claim reprocert.yml --evidence-root .

Generated GitHub workflows leave evidence uploads off by default.
Review claims, arguments, outputs and certificate excerpts for private data.
To retain these artifacts, set the repository variable REPROCERT_UPLOAD_EVIDENCE
to true after review. Keep the native test or application gate in place.

Edit reprocert.yml so the command and evidence describe your real project.
ReproCert is a verification layer; it does not replace your existing test,
benchmark, build, or research workflow.

Documentation:
https://github.com/AETHERXGLOBAL/reprocert
"""


def _workflow_template(profile: str) -> str:
    install_step = ""
    if profile == "pytest":
        install_step = """
      - name: Install project and test dependencies
        run: python -m pip install -e . pytest
"""
    return """name: ReproCert

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  reprocert:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false

      - name: Set up Python
        uses: actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97
        with:
          python-version: '3.13'

""" + install_step + """
      # This scaffold needs a version of @v1 that supports the generated claim.
      - name: Run ReproCert
        id: claim
        uses: AETHERXGLOBAL/reprocert@v1
        with:
          claim: reprocert.yml
          certificate: reprocert-certificate.json

      # Review report contents before enabling this workflow in a public project.
      - name: Select the current report only
        id: report
        if: ${{ !cancelled() && steps.claim.outputs.certificate-digest != '' }}
        shell: python
        env:
          CURRENT_DIGEST: ${{ steps.claim.outputs.certificate-digest }}
        run: |
          import json
          import os
          import re
          from pathlib import Path

          from reprocert.verification import verify_certificate

          cert = json.loads(Path("reprocert-certificate.json").read_text(encoding="utf-8"))
          verification = verify_certificate(cert, claim_path="reprocert.yml", evidence_root=".")
          if verification["status"] != "PASS":
              raise SystemExit("Claim, certificate or evidence no longer match.")
          if cert["integrity"]["certificate_sha256"] != os.environ["CURRENT_DIGEST"]:
              raise SystemExit("Certificate changed after the run.")
          directory = cert["run"].get("output_directory", "")
          if re.fullmatch(r"reprocert-run-[a-z0-9_]+", directory):
              for entry in cert["evidence"]:
                  if entry["path"] in (f"{directory}/benchmark.json", f"{directory}/reprocert-junit.xml"):
                      with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                          print("path=" + entry["path"], file=output)
                      break

      - name: Upload claim, certificate and available report
        if: ${{ !cancelled() && vars.REPROCERT_UPLOAD_EVIDENCE == 'true' && steps.report.outcome == 'success' }}
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a
        with:
          name: reprocert-certificate
          path: |
            reprocert.yml
            reprocert-certificate.json
            ${{ steps.report.outputs.path }}
          if-no-files-found: error
"""
