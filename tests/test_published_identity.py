"""Offline positive and negative controls for the post-release guard."""
from pathlib import Path
import runpy

import pytest


guard = runpy.run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/check_published_v1.py"))
api = guard["API"]


def records():
    return {
        f"{api}/releases/tags/v1.0.0": {
            "id": 407266279, "tag_name": "v1.0.0", "draft": False,
            "prerelease": False, "published_at": "2026-10-08T21:10:22Z",
        },
        guard["PYPI"]: {
            "info": {"name": "aetherx-reprocert", "version": "1.0.0"},
            "urls": [{"yanked": False, "packagetype": kind} for kind in ("sdist", "bdist_wheel")],
        },
        **{f"{api}/branches/{name}": {"name": name, "protected": True}
           for name in ("main", "v0.2", "v1")},
        f"{api}/rulesets?per_page=100": [
            {"id": uid, "target": kind, "enforcement": "active", "name": name}
            for uid, (kind, name) in guard["RULES"].items()
        ],
    }


def test_release_guard_rejects_missing_moved_or_withdrawn_identities():
    validate = guard["validate"]
    refs = dict(guard["REFS"])
    validate(refs, records().__getitem__)
    for ref in refs:
        with pytest.raises(ValueError):
            validate({**refs, ref: "0" * 40}, records().__getitem__)
    with pytest.raises(ValueError):
        validate({}, records().__getitem__)
    for key, field, value in [
        (f"{api}/releases/tags/v1.0.0", "draft", True),
        (f"{api}/releases/tags/v1.0.0", "id", 123),
        (f"{api}/branches/v1", "protected", False),
        (f"{api}/branches/main", "protected", False),
        (f"{api}/branches/v0.2", "protected", False),
        (guard["PYPI"], "urls", []),
    ]:
        data = records()
        data[key][field] = value
        with pytest.raises(ValueError):
            validate(refs, data.__getitem__)
    for index in range(3):
        data = records()
        data[f"{api}/rulesets?per_page=100"][index]["enforcement"] = "disabled"
        with pytest.raises(ValueError):
            validate(refs, data.__getitem__)
    with pytest.raises(KeyError):
        validate(refs, {}.__getitem__)
