"""Offline positive and negative controls for the post-release guard."""
from pathlib import Path
import runpy

import pytest


guard = runpy.run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/check_published_v1.py"))
api = guard["API"]
pypi = guard["PYPI"]
refs = guard["REFS"]
validate = guard["validate"]


def records():
    data = {
        **{f"{api}/branches/{name}": {"name": name, "protected": True}
           for name in ("main", "v0.2", "v1")},
        f"{api}/rulesets?per_page=100": [
            {"id": uid, "target": kind, "enforcement": "active", "name": name}
            for uid, (kind, name) in guard["RULES"].items()
        ],
    }
    data[f"{api}/branches/v1"]["commit"] = {"sha": refs["refs/heads/v1"]}
    for version, pin in guard["RELEASES"].items():
        data[f"{api}/releases/tags/v{version}"] = {
            "id": pin.github_id, "tag_name": f"v{version}", "draft": False,
            "prerelease": False, "published_at": "2026-10-08T21:10:22Z",
        }
        data[f"{pypi}/{version}/json"] = {
            "info": {"name": "aetherx-reprocert", "version": version},
            "urls": [
                {"filename": filename, "yanked": False, "packagetype": kind,
                 "digests": {"sha256": digest}}
                for filename, (kind, digest) in guard["distributions"](version).items()
            ],
        }
    return data


def test_guard_requires_every_release_channel_and_protection():
    validate(refs, records().__getitem__)
    for ref in refs:
        with pytest.raises(ValueError):
            validate({**refs, ref: "0" * 40}, records().__getitem__)
        with pytest.raises(ValueError):
            validate({k: v for k, v in refs.items() if k != ref}, records().__getitem__)
    for branch in ("main", "v0.2", "v1"):
        data = records()
        data[f"{api}/branches/{branch}"]["protected"] = False
        with pytest.raises(ValueError):
            validate(refs, data.__getitem__)
    data = records()
    data[f"{api}/branches/v1"]["commit"]["sha"] = "0" * 40
    with pytest.raises(ValueError):
        validate(refs, data.__getitem__)
    for index in range(len(guard["RULES"])):
        data = records()
        data[f"{api}/rulesets?per_page=100"][index]["enforcement"] = "disabled"
        with pytest.raises(ValueError):
            validate(refs, data.__getitem__)
    for endpoint in records():
        data = records()
        del data[endpoint]
        with pytest.raises(KeyError):
            validate(refs, data.__getitem__)


@pytest.mark.parametrize("version", ["1.0.0", "1.1.0"])
def test_guard_rejects_changed_release_and_pypi_identity(version):
    for field, value in [
        ("draft", True), ("prerelease", True), ("id", 123),
        ("tag_name", "v1.0.1"), ("published_at", None),
    ]:
        data = records()
        data[f"{api}/releases/tags/v{version}"][field] = value
        with pytest.raises(ValueError, match="GitHub"):
            validate(refs, data.__getitem__)
    for field in ("name", "version"):
        data = records()
        data[f"{pypi}/{version}/json"]["info"][field] = "other"
        with pytest.raises(ValueError, match="PyPI"):
            validate(refs, data.__getitem__)


@pytest.mark.parametrize("version", ["1.0.0", "1.1.0"])
@pytest.mark.parametrize("index", [0, 1])
def test_guard_requires_both_exact_unwithdrawn_artifacts(version, index):
    key = f"{pypi}/{version}/json"
    for field, value in [
        ("filename", "other.whl"), ("yanked", True), ("packagetype", "other"),
        ("digests", {"sha256": "0" * 64}),
    ]:
        data = records()
        data[key]["urls"][index][field] = value
        with pytest.raises(ValueError, match="distribution"):
            validate(refs, data.__getitem__)
    data = records()
    files = data[key]["urls"]
    files[index] = files[1 - index]
    with pytest.raises(ValueError, match="distribution"):
        validate(refs, data.__getitem__)
    files.pop(index)
    with pytest.raises(ValueError, match="file count"):
        validate(refs, data.__getitem__)
