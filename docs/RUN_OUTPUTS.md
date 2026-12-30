# Evidence produced by a run

Use an output declaration when a command must produce a file on every
invocation. Keep a string path when checking a file that may already exist.
ReproCert 1.1.0 supports output declarations in v1 claims. The 1.0.0 runner rejects this syntax.

## Upgrade the runner and verifier together

```sh
python -m pip install "aetherx-reprocert==1.1.0"
reprocert --version
```

Use [the 1.1.0 Action](INTEGRATION_GUIDE.md#github-action) in CI. Updating the package leaves existing claims and producer code unchanged. Keep old claim and evidence pairs until you have verified the replacement.

| File role | Evidence entry | Where ReproCert reads it |
| --- | --- | --- |
| Supplied data | `- input.json` | The working directory, even if the file predates this run |
| New report | `- output: benchmark.json` | The directory assigned to this invocation |

The new directory prevents accidental reuse of an earlier output. A program can still copy old bytes into it. Verification checks the recorded paths and hashes and cannot determine when the data was measured.

## Check a customized claim before running it

Use the same strict options with both commands. The first checks the
declarations without launching the claim. The second checks the exact
claim it will execute, even if the file changed after `doctor`.

```sh
reprocert doctor --claim my-claim.yml --strict-outputs --json
reprocert run my-claim.yml --strict-outputs -o certificate.json
```

Strict mode checks file sources and all evidence entries, regardless of
claim ID, filename, extension or whether the file already exists. It
also catches older file checks missing from `spec.evidence`. A missing
claim or a failed preflight makes `doctor` exit 1. A refused `run` exits
2 before executing the command or writing a certificate. It leaves any
earlier certificate untouched. Check the exit code before consuming files.

For each path flagged by `doctor`, choose its role.

- For a new result, use `apiVersion: reprocert.dev/v1`, declare
  `- output: report.json` and change the producer to write inside
  `REPROCERT_OUTPUT_DIR`. For [pytest and JUnit](PYTEST.md), pass
  `"${REPROCERT_OUTPUT_DIR}/report.xml"` as the argument after
  `--junitxml` and declare `- output: report.xml`.
- For a supplied input, declare a string such as `- input.json` and add
  `--allow-static-input input.json` to both commands. Repeat for each
  input. The option requires `--strict-outputs` and matches the exact
  claim spelling. No globbing, aliases or implicit exceptions apply.

The preflight never rewrites a claim. It applies to that `doctor` or
`run` invocation only. It does not persist in a certificate, apply to
`suite`, or override the [legacy template guard](#compatibility-and-limits).
Claims using only process observations such as stdout need no file
declarations.

## Try a benchmark with one supplied input

Create these three files in an empty directory. This example times a
small sort to demonstrate the workflow. Choose an appropriate workload
and threshold for your own project.

**input.json**

```json
[20, 8, 2, 5, 12, 3]
```

**benchmark.py**

```python
import json
import os
from pathlib import Path
from statistics import median
from timeit import repeat

values = json.loads(Path("input.json").read_text(encoding="utf-8"))
seconds = repeat(lambda: sorted(values), number=100, repeat=7)
result = {"median_ms": median(seconds) * 1000 / 100}
target = Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json"
target.write_text(json.dumps(result), encoding="utf-8")
```

**reprocert.yml**

```yaml
apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: sort-latency
spec:
  command: [python, benchmark.py]
  evidence:
    - input.json
    - output: benchmark.json
  checks:
    - id: median
      source: {type: json, path: benchmark.json, pointer: /median_ms}
      op: lt
      expected: 1000
```

```sh
reprocert doctor --strict-outputs --allow-static-input input.json
reprocert run reprocert.yml --strict-outputs --allow-static-input input.json -o cert.json
reprocert verify cert.json --claim reprocert.yml --evidence-root .
```

Try removing `--allow-static-input input.json` from the run command.
The preflight will refuse the unclassified file. Restoring the flag
authorizes only that input. If the command exits successfully without
writing `benchmark.json`, the verdict is `INCONCLUSIVE` even with an
older passing report on disk.

## Benchmark migration

Run `reprocert init benchmark` in a fresh directory to inspect the template.
For an existing project, edit the claim and producer together. Preserve your
command, metric and threshold. In `spec.evidence`, change
`- benchmark.json` to `- output: benchmark.json`. Keep the check's logical
path. After taking a measurement, write the result to
`Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json"` as in the
[complete example](#try-a-benchmark-with-one-supplied-input).

Leave the file absent when measurement is skipped. Writing to a fixed
`benchmark.json` in the project root cannot satisfy the new claim.
If your tool takes the output path as an argument, use a complete argv
element such as `"${REPROCERT_OUTPUT_DIR}/benchmark.json"`. ReproCert
replaces this element with the declared working-directory-relative path.
It does no shell expansion or substitution inside other arguments.

## Path and execution contract

- Each invocation with declared outputs creates a new `reprocert-run-*` directory under the
  working directory. The command still starts in its original working
  directory. The child receives the absolute directory in
  `REPROCERT_OUTPUT_DIR`, under `/workspace` for the Docker profile.
- With at least one output declaration, list every file used by a check
  in `spec.evidence`. For example, add `- baseline.json` alongside the
  output to check a supplied baseline. Spell each `source.path` exactly
  as declared. Every declared output is required, even without a check.
- Give outputs unique relative names, using forward slashes for nested
  paths. Producers create any subdirectories. Use portable filenames.
  Empty components, dot segments, trailing dots or spaces, control
  characters, Windows device names, and `\ : * ? " < > | $ %` are rejected.
  A name cannot identify both a supplied input and an output.
- Only regular files are accepted as outputs. Symlinks, junctions, and
  files with other hard links are rejected. A new file with identical bytes
  is valid. Timestamps and changes in content do not determine freshness.
- An accepted command exit with missing or unreadable evidence gives
  `INCONCLUSIVE` (3). A resolved false check gives `FAIL` (1).
  A timeout, failure to start or unexpected exit gives `ERROR` (4).
  A successful check with all required evidence gives `PASS` (0).

## Verification and retention

```sh
reprocert run reprocert.yml -o certificate.json
reprocert verify certificate.json --claim reprocert.yml --evidence-root .
```

Use the working directory as `--evidence-root`. For offline verification,
copy the claim, certificate, and only the files listed in
`certificate.evidence`, preserving their paths under the new evidence root.
Review certificates and evidence for private data before sharing.
The certificate records `run.output_directory`, the actual argv, and
concrete relative paths for checks and evidence. Supplying the claim checks
these bindings. Supplying the evidence root checks the recorded file hashes.
A faithful record of a failed or inconclusive run can verify successfully.

Keep earlier evidence until it is safe to discard. ReproCert never cleans
these directories automatically. Exclude `reprocert-run-*/` from version
control. Use distinct certificate destinations for simultaneous runs.
Retain the generated pytest claim with each corresponding certificate.

## Compatibility and limits

Existing v1 and v1alpha1 string evidence still reads working-directory
files, which may predate execution. The exact unmodified benchmark and
pytest claims from `reprocert init` in v1.0.0 have a narrow migration
guard. If the old target exists, the runner refuses to start and emits
`ERROR` without collecting that file. Use a clean workspace or migrate.
A modified claim can have a different identity and still use static paths.
The legacy preflight cannot isolate concurrent writers.

A new directory prevents accidental reuse across invocations. Producers
still control the bytes they write. They can copy an earlier result, run
other processes, or modify files while they are being read. Run trusted
commands with exclusive write access to their own outputs, and finish
writing before exit. Offline verification cannot establish when data was
measured, authenticate a producer, or rule out concurrent modification.

## Certificate destinations

Choose a separate file for each certificate. The 1.1.0 CLI checks the
destination for `run` before execution and before saving, including paths
used only by checks. The Action checks its final destination as well.
The native pytest CLI protects the generated claim and JUnit paths. Keep
the generated claim in an isolated working directory for concurrent runs.
For a suite, set a separate report and certificate directory yourself.
