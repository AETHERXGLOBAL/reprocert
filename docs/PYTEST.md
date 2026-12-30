# Pytest-Native Adapter

Use `reprocert pytest` in an environment where pytest and the project's test dependencies are installed. The adapter creates a claim and records the test result.

## Run

```bash
reprocert pytest --workdir . --output pytest-certificate.json -- -q
```

Arguments after `--` are passed to pytest.

## Why this is not just `pytest && reprocert`

Pytest uses distinct process exit codes. In particular, exit code `1` means tests ran and at least one failed.

ReproCert's adapter preserves that distinction:

- pytest exit `0` + zero JUnit failures/errors → `PASS`;
- pytest exit `1` + failed JUnit checks → `FAIL`;
- unexpected pytest exit codes → `ERROR`;
- unresolved JUnit evidence → `INCONCLUSIVE`.

This prevents a normal test failure from being mislabeled as an infrastructure/execution error.

## Generated artifacts

The adapter writes:

- `.reprocert-pytest-claim.json` — the explicit generated claim;
- `reprocert-run-<id>/.reprocert-pytest-junit.xml` by default in 1.1.0, containing this run's JUnit evidence
- the certificate path selected with `--output`.

Supply the generated claim to `reprocert verify` and pass the working
directory as `--evidence-root`. The 1.0.0 adapter used a fixed
JUnit file. In 1.1.0, `--junit reports/tests.xml` selects a
path inside the new run directory. Find the actual file in the certificate's
`evidence` array. Keep the claim before rerunning with different arguments.

To migrate an existing `reprocert init pytest` claim, use
`- output: reprocert-junit.xml` in `spec.evidence`. Change the argv element
after `--junitxml` to `"${REPROCERT_OUTPUT_DIR}/reprocert-junit.xml"`.
Keep both JUnit checks pointed at `reprocert-junit.xml`.
See [Evidence produced by a run](RUN_OUTPUTS.md) for compatibility and limits.

## Boundary

The adapter does not establish test completeness. A passing pytest suite is evidence only for the declared test scope.
