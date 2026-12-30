"""Read-only checks for the already authorized initial stable release.

An advance of the stable channel needs a separately reviewed update to the
expected commit. No source identity is learned from the candidate checkout.
"""
import json
import subprocess
import urllib.request


API = "https://api.github.com/repos/AETHERXGLOBAL/reprocert"
PYPI = "https://pypi.org/pypi/aetherx-reprocert/1.0.0/json"
SOURCE = "1b471deafc747909fb419a05048546bc74bd4c29"
REFS = {"refs/heads/v1": SOURCE, "refs/tags/v1.0.0": SOURCE}
RULES = {
    24430571: ("tag", "Protect release v0.2.2a1"),
    24747076: ("tag", "Protect immutable v1 releases"),
    24751782: ("branch", "Protect stable v1 channel"),
}


def read(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def validate(refs, get=read):
    if refs != REFS:
        raise ValueError("Unauthorized release or channel reference change")
    release = get(f"{API}/releases/tags/v1.0.0")
    if (
        release.get("id") != 407266279
        or release.get("tag_name") != "v1.0.0"
        or release.get("draft") is not False
        or release.get("prerelease") is not False
        or not release.get("published_at")
    ):
        raise ValueError("Unexpected public GitHub release")
    dist = get(PYPI)
    if (dist["info"]["name"], dist["info"]["version"]) != ("aetherx-reprocert", "1.0.0"):
        raise ValueError("Unexpected PyPI project or version")
    types = {item["packagetype"] for item in dist["urls"] if item.get("yanked") is False}
    if not {"sdist", "bdist_wheel"}.issubset(types):
        raise ValueError("Missing or withdrawn PyPI distribution")
    for branch in ("main", "v0.2", "v1"):
        record = get(f"{API}/branches/{branch}")
        if record["name"] != branch or record["protected"] is not True:
            raise ValueError(f"Protection missing on {branch}")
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
    print("PASS published v1.0.0 and stable channel", SOURCE)
