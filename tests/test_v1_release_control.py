from __future__ import annotations

from pathlib import Path
import runpy
import tomllib
import yaml


def test_release_workflow_binds_tag_version_and_main_source() -> None:
    workflow = Path(".github/workflows/release.yml").read_text(encoding="utf-8")

    assert "types: [published]" in workflow
    assert "RELEASE_TAG: ${{ github.event.release.tag_name }}" in workflow
    assert 'expected = f"v{version}"' in workflow
    assert 'git fetch --no-tags origin main' in workflow
    assert 'released="$(git rev-parse HEAD)"' in workflow
    assert 'current_main="$(git rev-parse FETCH_HEAD)"' in workflow
    assert 'test "$released" = "$current_main"' in workflow
    assert "persist-credentials: false" in workflow
    assert "fetch-depth: 0" in workflow


def test_release_workflow_uses_trusted_publishing_and_pinned_actions() -> None:
    workflow = Path(".github/workflows/release.yml").read_text(encoding="utf-8")

    assert "environment:\n      name: pypi" in workflow
    assert "id-token: write" in workflow
    assert "PYPI_TOKEN" not in workflow
    assert "pypa/gh-action-pypi-publish@dc37677b2e1c63e2034f94d8a5b11f265b73ba33" in workflow
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in workflow
    assert "actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97" in workflow
    assert "actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a" in workflow
    assert "actions/download-artifact@3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c" in workflow


def test_both_releases_and_separately_authorized_channel_are_pinned() -> None:
    from reprocert import __version__

    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["version"] == __version__ == "1.1.0"
    published = runpy.run_path(".github/scripts/check_published_v1.py")
    assert published["REFS"] == {
        "refs/tags/v1.0.0": "1b471deafc747909fb419a05048546bc74bd4c29",
        "refs/tags/v1.1.0": "e308e98bd07e577870f78ee968205047ad256516",
        "refs/heads/v1": "e308e98bd07e577870f78ee968205047ad256516",
    }
    releases = published["RELEASES"]
    assert releases["1.0.0"].github_id == 407266279
    assert releases["1.1.0"].github_id == 503592599
    assert "Development Status :: 5 - Production/Stable" in data["project"]["classifiers"]


def test_action_contract_remains_stable_and_bounded() -> None:
    action = yaml.safe_load(Path("action.yml").read_text(encoding="utf-8"))

    assert set(action["inputs"]) == {"claim", "certificate", "python-version"}
    assert action["inputs"]["claim"]["required"] is True
    assert action["inputs"]["certificate"]["default"] == "reprocert-certificate.json"
    assert set(action["outputs"]) == {"verdict", "certificate", "certificate-digest"}
    assert action["runs"]["using"] == "composite"


def test_public_consumers_pair_packages_with_their_exact_released_source() -> None:
    releases = runpy.run_path(".github/scripts/check_published_v1.py")["RELEASES"]
    workflows = Path(".github/workflows")
    evaluator = yaml.safe_load((workflows / "technical-evaluation.yml").read_text(encoding="utf-8"))
    job = evaluator["jobs"]["public-evaluator-path"]
    pairs = job["strategy"]["matrix"]["include"]
    assert {row["version"]: row["source"] for row in pairs} == {
        version: pin.source for version, pin in releases.items()
    }
    checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["ref"] == "${{ matrix.source }}"
    assert job["env"]["RELEASE_VERSION"] == "${{ matrix.version }}"
    assert any("aetherx-reprocert==$RELEASE_VERSION" in step.get("run", "") for step in job["steps"])

    public = yaml.safe_load((workflows / "v1-public-consumer-qualification.yml").read_text(encoding="utf-8"))
    assert public["permissions"] == {"contents": "read"}
    jobs = public["jobs"]
    matrix = jobs["public-pypi-matrix"]["strategy"]["matrix"]
    assert set(matrix["os"]) == {"ubuntu-24.04", "windows-latest", "macos-latest"}
    assert set(matrix["python"]) == {"3.11", "3.12", "3.13", "3.14"}
    assert matrix["version"] == ["1.1.0"] and matrix["distribution"] == ["bdist_wheel"]
    assert ("1.1.0", "sdist") in {(row["version"], row["distribution"]) for row in matrix["include"]}
    for name, ref in (("public-pinned-action", releases["1.1.0"].source), ("public-v1-action", "v1")):
        assert any(step.get("uses") == f"AETHERXGLOBAL/reprocert@{ref}" for step in jobs[name]["steps"])
