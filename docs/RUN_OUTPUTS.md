# Evidence produced by a run

Use an output declaration when a command must produce a file on every
invocation. Keep a string path when checking a file that may already exist.
This source revision adds outputs to v1. The published 1.0.0 runner rejects
the new object syntax. Use a runner and verifier built from a revision with
output support, including in CI.

## Benchmark migration

Run `reprocert init benchmark` in a fresh directory to inspect the template.
For an existing project, edit the claim and producer together. Preserve your
command, metric and threshold. In `spec.evidence`, change
`- benchmark.json` to `- output: benchmark.json`. The check keeps its logical
path. A complete example is shown below.

```yaml
apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: latency
spec:
  command: [python, benchmark.py]
  evidence:
    - output: benchmark.json
  checks:
    - id: median
      source: {type: json, path: benchmark.json, pointer: /median_ms}
      op: lt
      expected: 1000
```

Write the result in `benchmark.py` after measuring `median_ms`.

```python
import json
import os
from pathlib import Path

result = Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "benchmark.json"
result.write_text(json.dumps({"median_ms": median_ms}), encoding="utf-8")
```

Leave the file absent when measurement is skipped. Writing to a fixed
`benchmark.json` in the project root cannot satisfy the new claim.
If your tool takes the output path as an argument, use a complete argv
element such as `"${REPROCERT_OUTPUT_DIR}/benchmark.json"`. ReproCert
replaces this element with the declared working-directory-relative path.
It does no shell expansion or substitution inside other arguments.

## Path and execution contract

- Each invocation creates a new `reprocert-run-*` directory under the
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
