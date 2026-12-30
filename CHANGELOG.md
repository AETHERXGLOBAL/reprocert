# Changelog

All notable public project changes are recorded here.

## [1.1.0](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0) — Outputs for each run

- Declare generated files as `output` entries in v1 claims. The producer receives a new `REPROCERT_OUTPUT_DIR` on each run. If an accepted command omits a required output, the verdict is `INCONCLUSIVE`.
- Check file declarations with `doctor --strict-outputs` and `run --strict-outputs`. Use `--allow-static-input` for each intentionally supplied file.
- Read the native pytest report from the path recorded in the certificate. Benchmark and pytest templates now use run-specific outputs.
- The CLI checks certificate destinations for conflicts. The Action stages and verifies a new certificate before exposing its digest.
- Existing string paths still allow pre-existing files. Review [migration and rollback](docs/COMPATIBILITY.md) before changing runners or consumers.

[PyPI 1.1.0](https://pypi.org/project/aetherx-reprocert/1.1.0/) · [Publication run](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52706034407) · [Public consumer checks](https://github.com/AETHERXGLOBAL/reprocert/pull/48)

## [1.0.0](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.0.0) — First stable release

Established the v1 claim, certificate, policy and suite formats, retained support for reading eligible Alpha records and introduced the protected `@v1` channel. See the [original release evidence](docs/STATUS.md#historical-stable-v100).

## 0.2.2a1 — Self-service public alpha

### Added

- `reprocert init` for pytest, command and benchmark scaffolding;
- conservative pytest auto-detection;
- optional generated GitHub Actions workflow using the stable v0.2 channel;
- overwrite protection unless `--force` is explicit;
- `reprocert doctor` for project/readiness diagnostics;
- five-minute self-service onboarding guide;
- troubleshooting guide;
- PyPI Trusted Publishing release workflow using GitHub OIDC;
- release tag/package-version identity check.

### Distribution

Published to PyPI as `aetherx-reprocert==0.2.2a1` through GitHub OIDC / PyPI Trusted Publishing. The public GitHub `v0.2` channel remains available as an alternate installation and GitHub Action channel.

## Unreleased — v0.2.1 adoption layer

### Added

- `reprocert pytest` native convenience adapter;
- accepted exit-code contracts so domain failures can remain `FAIL` rather than becoming `ERROR`;
- digest-pinned hardened Docker execution profile;
- `reprocert policy` and machine-readable policy results;
- policy schema and reference policies;
- real Docker integration validation on GitHub-hosted Ubuntu;
- JUnit XML evidence size limit.

### Security / semantics

- mutable container image tags are rejected;
- container profile forces network-none, read-only root, capability drop and no-new-privileges;
- policy evaluation verifies certificate integrity before applying acceptance rules;
- policy results remain separate from claim verdicts.

## v0.2.0a1 — Integration-depth development line

### Added

- multi-claim suites;
- JUnit XML observations;
- privacy-minimized custom attestation predicate;
- richer automation outputs;
- general + custom GitHub Artifact Attestation reference flow.

## 0.1.0a1 — Initial public-alpha package identity

Initial public source baseline with single-claim execution, evidence hashing, offline verification, cross-platform CI and reusable GitHub Action.

A package-version identifier does not by itself imply publication to a package registry or a GitHub Release.
