"""Verify the published v1 releases and the separately approved Action channel.

Keep the pins independent of the working tree, live API responses and branch
order. Publishing a new version does not authorize promotion of the channel.
"""
import json
import re
import subprocess
from typing import NamedTuple
import urllib.request


API = "https://api.github.com/repos/AETHERXGLOBAL/reprocert"
PYPI = "https://pypi.org/pypi/aetherx-reprocert"


class Release(NamedTuple):
    source: str
    github_id: int
    wheel_sha256: str
    sdist_sha256: str


RELEASES = {
    "1.0.0": Release(
        "1b471deafc747909fb419a05048546bc74bd4c29",
        407266279,
        "9d8ba12e293d5d8e17a407b6c474c9fbccb38276349cb8df4096852ee199ca87",
        "d35586579a75a6c30951a1e24153d2566ae8fa815b73533ec34bc80a6a9bad97",
    ),
    "1.1.0": Release(
        "e308e98bd07e577870f78ee968205047ad256516",
        503592599,
        "d86c6b85129c0ee46ca1ab22f1c64ae2e3747690b01f5513302c33f73bfd8f89",
        "24ca2b3796c21589478384dec97a456ba3ef9d010d7c6d526fff36dc8b19f412",
    ),
}
CHANNEL_VERSION = "1.1.0"
REFS = {
    "refs/heads/v1": RELEASES[CHANNEL_VERSION].source,
    **{f"refs/tags/v{version}": release.source for version, release in RELEASES.items()},
}
RULES = {
    24430571: ("tag", "Protect release v0.2.2a1"),
    24747076: ("tag", "Protect immutable v1 releases"),
    24751782: ("branch", "Protect stable v1 channel"),
}


def read(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def distributions(version):
    release = RELEASES[version]
    return {
        f"aetherx_reprocert-{version}-py3-none-any.whl": ("bdist_wheel", release.wheel_sha256),
        f"aetherx_reprocert-{version}.tar.gz": ("sdist", release.sdist_sha256),
    }


def validate_release(version, get):
    pin = RELEASES[version]
    tag = f"v{version}"
    release = get(f"{API}/releases/tags/{tag}")
    if (
        pin.github_id <= 0
        or release.get("id") != pin.github_id
        or release.get("tag_name") != tag
        or release.get("draft") is not False
        or release.get("prerelease") is not False
        or not release.get("published_at")
    ):
        raise ValueError(f"Unexpected public GitHub release for {tag}")

    dist = get(f"{PYPI}/{version}/json")
    if (dist["info"]["name"], dist["info"]["version"]) != ("aetherx-reprocert", version):
        raise ValueError(f"Unexpected PyPI project or version for {tag}")
    expected = distributions(version)
    if len(dist["urls"]) != len(expected):
        raise ValueError(f"Unexpected PyPI file count for {tag}")
    for item in dist["urls"]:
        filename = item["filename"]
        sha256 = item["digests"]["sha256"]
        if (
            item.get("yanked") is not False
            or not re.fullmatch(r"[0-9a-f]{64}", sha256)
            or expected.pop(filename, None) != (item["packagetype"], sha256)
        ):
            raise ValueError(f"Missing, changed or withdrawn distribution for {tag}: {filename}")


def validate(refs, get=read):
    if refs != REFS:
        raise ValueError("Unauthorized release or channel reference change")
    for version in RELEASES:
        validate_release(version, get)
    for branch in ("main", "v0.2", "v1"):
        record = get(f"{API}/branches/{branch}")
        if record["name"] != branch or record["protected"] is not True:
            raise ValueError(f"Protection missing on {branch}")
        if branch == "v1" and record["commit"]["sha"] != REFS["refs/heads/v1"]:
            raise ValueError("Public v1 branch and Git reference disagree")
    active = {
        rule["id"]: (rule["target"], rule["name"])
        for rule in get(f"{API}/rulesets?per_page=100")
        if rule["enforcement"] == "active"
    }
    for identity, expected in RULES.items():
        if active.get(identity) != expected:
            raise ValueError(f"Release ruleset missing or changed ({identity})")


if __name__ == "__main__":
    output = subprocess.check_output(
        ["git", "ls-remote", "--exit-code", "https://github.com/AETHERXGLOBAL/reprocert.git", *REFS],
        text=True,
    )
    validate({ref: sha for sha, ref in (line.split() for line in output.splitlines())})
    for version, release in RELEASES.items():
        print(f"PASS v{version} release {release.github_id} at {release.source}")
        for filename, (_, digest) in distributions(version).items():
            print(f"{digest}  {filename}")
    print("PASS protected v1 channel", CHANNEL_VERSION, REFS["refs/heads/v1"])
