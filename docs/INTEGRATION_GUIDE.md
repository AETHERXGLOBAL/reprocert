# Integration Guide

## Self-service local CLI

```bash
python -m pip install "git+https://github.com/AETHERXGLOBAL/reprocert.git@v1"
reprocert init --github-actions
reprocert doctor
reprocert run reprocert.yml -o certificate.json
reprocert verify certificate.json --claim reprocert.yml --evidence-root .
reprocert inspect certificate.json --json
```

The init command supports `pytest`, `command`, and `benchmark` profiles. It refuses to overwrite existing generated files unless `--force` is supplied.

For the benchmark and pytest profiles in this source revision, see
[Evidence produced by a run](RUN_OUTPUTS.md). A producer must write its
declared outputs into a fresh directory on each invocation. The released
1.0.0 runner cannot execute claims using the new output syntax.

## Multi-claim suite

```bash
reprocert suite examples/suite.yml \
  --output suite-report.json \
  --certificate-dir .reprocert/certificates \
  --json
```

## JUnit-producing test systems

Generate JUnit XML using the native test framework, then point a ReproCert check at the file:

```yaml
source:
  type: junit
  path: junit.xml
  metric: failures
op: eq
expected: 0
```

## GitHub Action

```yaml
permissions:
  contents: read

steps:
  - uses: actions/checkout@v7

  - uses: AETHERXGLOBAL/reprocert@v1
    id: reprocert
    with:
      claim: path/to/claim.yml
      certificate: reprocert-certificate.json

  - run: |
      echo "Verdict: ${{ steps.reprocert.outputs.verdict }}"
      echo "Digest: ${{ steps.reprocert.outputs.certificate-digest }}"
```

## Custom attestation predicate

```bash
reprocert predicate reprocert-certificate.json \
  --output reprocert-predicate.json
```

In GitHub Actions, `actions/attest@v4` supports custom predicates using `predicate-type` and `predicate-path`. See the repository's `attested-demo.yml` for the exact working reference.

## Pull-request safety

A ReproCert claim can execute code. Do not run untrusted claim changes with secrets or elevated permissions.

Prefer:

- `pull_request`, not `pull_request_target`, for untrusted code execution;
- `contents: read` unless additional permissions are necessary;
- separate trusted publication/attestation jobs from untrusted test jobs when appropriate.

## Other CI providers

The ReproCert CLI has no GitHub Actions runtime dependency. Any CI system that can install Python 3.11+ and run commands can execute claims or suites and retain the resulting JSON artifacts.

Producer authentication is provider-specific and remains separate from local ReproCert verification.

## Generated workflow and failure evidence

Use the generated workflow with a reviewed Action revision supporting run
outputs. The published v1.0.0 Action does not support these new templates.
Before the major channel includes this change, use the exact reviewed
candidate commit in an isolated test, or wait for the release.

The Action stages a new certificate, checks the process status, claim,
certificate and files, and exposes a digest only for that invocation.
A failed verdict still fails the job. Artifact upload is off by default. Set the
repository variable `REPROCERT_UPLOAD_EVIDENCE` to `true` only after reviewing
the claim, command arguments, report and certificate excerpts. When enabled,
the project-root scaffold
selects the current benchmark JSON or pytest XML by its exact recorded
path, rechecks the files and retains the claim and certificate on non-PASS
outcomes. It never searches earlier run directories. For other layouts,
adjust the evidence root and allowlist explicitly. Review test output and
certificate excerpts for private data before enabling artifact uploads.

## Release checks for source changes

The initial stable release was published on 8 October 2026. Historical
pre-publication checks requiring its absence now verify the authorized
tag and channel commit, published GitHub release, available PyPI wheel
and source distribution, protected branches, and active release rulesets.
An unexpected channel move or an unavailable record fails these checks.
The publisher and its authorization requirements have not changed.
