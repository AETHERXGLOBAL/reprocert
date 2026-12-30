# Claim Format

Use `reprocert.dev/v1` for new claims. Legacy `reprocert.dev/v1alpha1` claims remain readable and take string inputs only.

## Minimal structure

```yaml
apiVersion: reprocert.dev/v1
kind: ReproducibilityClaim
metadata:
  id: unique-claim-id
  title: Human-readable title
spec:
  command: [python, -c, "print('Checking supplied data')"]
  timeout_seconds: 300
  evidence:
    - results.json
  checks:
    - id: result-check
      source:
        type: json
        path: results.json
        pointer: /value
      op: lt
      expected: 10
```

## Command

`spec.command` must be a non-empty list of strings. ReproCert does not pass the declaration through a shell.

## Evidence

`spec.evidence` lists files whose SHA-256 and size will be recorded in the certificate.

Paths must remain within the declared working directory. In this example,
`results.json` is an existing input such as `{"value": 7}`. For a generated file,
use `- output: results.json` with ReproCert 1.1.0. Write the file under
`REPROCERT_OUTPUT_DIR` and keep the check's `source.path` as `results.json`.
See [run outputs](RUN_OUTPUTS.md) for the full example and strict checks.

## Observation source types

- `json` — read JSON and optionally resolve a JSON Pointer;
- `text` — read UTF-8 text;
- `junit` — read a named test metric from JUnit XML;
- `stdout` / `stderr` — observe process output;
- `exit_code` — observe process exit state;
- `file_sha256` — observe exact file digest;
- `file_size` — observe file size.

## Operators

`eq`, `ne`, `lt`, `le`, `gt`, `ge`, `approx`, `contains`

`approx` requires a non-negative `abs_tolerance`.

See the [v1 schema](../schemas/claim-v1.schema.json) and the [legacy schema](../schemas/claim-v1alpha1.schema.json).
