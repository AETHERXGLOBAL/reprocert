# Integration Guide

## Local CLI

Start in an empty directory with a Python 3.11–3.14 virtual environment activated.

```sh
python -m pip install "aetherx-reprocert==1.1.0"
reprocert init command --github-actions
reprocert doctor --strict-outputs
reprocert run reprocert.yml --strict-outputs -o certificate.json
reprocert verify certificate.json --claim reprocert.yml --evidence-root .
reprocert inspect certificate.json --json
```

Choose `pytest` or `benchmark` instead of `command` if you need a report. Review the [migration guide](RUN_OUTPUTS.md) before updating existing projects. The producer must write generated files inside `REPROCERT_OUTPUT_DIR`. A string path can read a file from an earlier run.

Review all generated files before committing them. `init` only replaces existing files when explicitly called with `--force`.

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

For the generated command example, save this as a workflow or adapt the steps to an existing job. Install any project-specific dependencies before running your claim.

```yaml
name: Verify claim
on: [pull_request]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: AETHERXGLOBAL/reprocert@e308e98bd07e577870f78ee968205047ad256516
        id: reprocert
        with:
          claim: reprocert.yml
          certificate: reprocert-certificate.json
      - run: |
          echo "Verdict: ${{ steps.reprocert.outputs.verdict }}"
          echo "Digest: ${{ steps.reprocert.outputs.certificate-digest }}"
```

The commit above pins [v1.1.0](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0). To follow the protected stable branch, use `AETHERXGLOBAL/reprocert@v1`. The CLI's `--strict-outputs` flag applies to the command you run locally. The Action enforces the declarations in its claim and has no separate strict-mode input.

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

The generated benchmark and pytest workflows use `@v1`. If you use a pinned 1.0.0 Action, update the pin before introducing `output` entries. See [version selection](COMPATIBILITY.md#choosing-an-action-reference).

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

The [release guard](../.github/scripts/check_published_v1.py) checks both stable tags and source commits, GitHub release IDs, the PyPI wheel and source archive hashes, the protected channel and the release rulesets. Publication and channel promotion are separate decisions. See [publishing](PUBLISHING.md).
