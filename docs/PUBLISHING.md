# Publishing ReproCert

## Current release

```sh
python -m pip install "aetherx-reprocert==1.1.0"
```

[GitHub v1.1.0](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0) and the [PyPI files for 1.1.0](https://pypi.org/project/aetherx-reprocert/1.1.0/#files) correspond to commit [`e308e98bd07e577870f78ee968205047ad256516`](https://github.com/AETHERXGLOBAL/reprocert/commit/e308e98bd07e577870f78ee968205047ad256516). [Release run #52706034407](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52706034407) built the distributions and published them through PyPI Trusted Publishing.

[PR #48](https://github.com/AETHERXGLOBAL/reprocert/pull/48) covers consumption of the published package and the exact Action commit. The [release guard](../.github/scripts/check_published_v1.py) pins both stable releases and the approved channel source independently. See [release history](STATUS.md) for the original 1.0.0 qualification.

## Security model

The release workflow uses PyPI Trusted Publishing through GitHub OIDC. It does not require a long-lived PYPI_TOKEN secret.

The publishing job is isolated behind the GitHub environment named pypi and runs only when a GitHub Release is published.

## Trusted Publisher configuration

Trusted Publishing is configured and the first PyPI publication has completed successfully.

Current publisher identity:

- PyPI project: aetherx-reprocert
- GitHub owner: AETHERXGLOBAL
- Repository: reprocert
- Workflow: release.yml
- Environment: pypi

The release workflow uses GitHub OIDC and does not require a long-lived PyPI API token.

## Release identity

The GitHub release tag must match the version in `pyproject.toml` with a leading `v`. For package `1.1.0`, the tag is `v1.1.0`. The [release workflow](../.github/workflows/release.yml) compares the checked-out release commit with the current `main` head before building. A mismatch stops publication.

## Stable GitHub channel

The protected `v1` branch follows approved stable releases. It advanced from the [original 1.0.0 source](https://github.com/AETHERXGLOBAL/reprocert/tree/v1.0.0) to the 1.1.0 source. Each forward move requires separate qualification. The release tag and PyPI version remain fixed when the branch moves.

```sh
python -m pip install "git+https://github.com/AETHERXGLOBAL/reprocert.git@v1"
```

Use this install only when you want to follow the branch. For repeatable deployments, pin the PyPI version or [the exact Action commit](INTEGRATION_GUIDE.md#github-action). The `v0.2` branch remains available for historical Alpha reproduction.

## First published release

The first PyPI release was published as:

- package version: `0.2.2a1`
- GitHub release tag: `v0.2.2a1`
- channel: public alpha / pre-release

