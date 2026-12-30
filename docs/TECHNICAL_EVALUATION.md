# ReproCert — Technical Evaluation Pack v1

**Purpose:** give an external engineer one bounded, independently runnable path from public installation to machine-readable evidence in roughly 5–10 minutes.

This evaluation pairs the [1.1.0 PyPI distribution](https://pypi.org/project/aetherx-reprocert/1.1.0/) with the tests from [the exact release](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0). Each version must use its own test checkout. The [evaluation workflow](../.github/workflows/technical-evaluation.yml) also retains the historical 1.0.0 pair.

## What this evaluation exercises

The path below checks the public PyPI distribution against ReproCert's own public test repository through the pytest-native adapter. It produces:

- an explicit generated claim;
- JUnit evidence;
- a ReproCert certificate;
- an independently repeatable verification step.

It is intentionally narrow. It demonstrates the claim-to-evidence workflow; it does not prove that ReproCert is suitable for every project or that a passing test suite is complete.

## 1. Clean evaluator environment

Use Git, Python 3.11–3.14 and a POSIX shell for the commands below. The acquisition steps require access to GitHub and PyPI. Review the checkout before running its tests.

```bash
git clone --depth 1 --branch v1.1.0 https://github.com/AETHERXGLOBAL/reprocert.git
cd reprocert
test "$(git rev-parse HEAD)" = e308e98bd07e577870f78ee968205047ad256516 || exit 1

python -m venv .venv
. .venv/bin/activate
python -m pip install "aetherx-reprocert==1.1.0" "pytest>=8.3,<10"
test "$(reprocert --version)" = "reprocert 1.1.0" || exit 1
```

Use the installed distribution throughout. An editable install of this checkout would change the code under evaluation.

## 2. Execute the bounded evaluation

```bash
reprocert pytest \
  --workdir . \
  --output technical-evaluation-certificate.json \
  -- -q
```

A successful suite gives `ReproCert verdict: PASS`. The native adapter writes `.reprocert-pytest-claim.json` and stores JUnit XML under a directory created for this run. Print the exact evidence paths from the certificate.

```bash
python -c "import json, pathlib; data = json.loads(pathlib.Path('technical-evaluation-certificate.json').read_bytes()); print(*[r['path'] for r in data['evidence']])"
```

In 1.1.0, expect `reprocert-run-<id>/.reprocert-pytest-junit.xml`. Version 1.0.0 wrote the XML in the project root.

## 3. Verify the produced certificate

```bash
reprocert verify \
  technical-evaluation-certificate.json \
  --claim .reprocert-pytest-claim.json \
  --evidence-root .
```

The verification step is local. It does not call an AETHER X service.

## 4. Evidence to retain

For a reproducible evaluation record, retain or attach:

- `technical-evaluation-certificate.json`;
- `.reprocert-pytest-claim.json`;
- the JUnit file at its recorded relative path, including the run directory
- Python version;
- `reprocert` package version;
- repository commit SHA used for the evaluation.

Suggested environment capture:

```bash
python --version
python -m pip show aetherx-reprocert
git rev-parse HEAD
```

## 5. Negative-path review

A useful evaluator should inspect more than a happy path. ReproCert distinguishes:

- `PASS` — declared checks passed;
- `FAIL` — execution completed and a declared check was false;
- `INCONCLUSIVE` — execution completed but required evidence could not be adjudicated;
- `ERROR` — the declared execution could not run as specified.

For the exact semantics and additional examples, use:

- [`QUICKSTART_5_MIN.md`](./QUICKSTART_5_MIN.md)
- [`PYTEST.md`](./PYTEST.md)
- [`JUNIT.md`](./JUNIT.md)
- [`THREAT_MODEL.md`](./THREAT_MODEL.md)

## 6. What a successful run establishes

A successful run supports only a bounded statement such as:

> The evaluator independently installed the public ReproCert distribution, executed the declared public test scope, produced a machine-readable certificate, and verified that certificate against the recorded claim and evidence.

It does **not** establish:

- scientific truth;
- benchmark fairness;
- security of the evaluated software;
- test completeness;
- production readiness;
- third-party adoption;
- endorsement of AETHER X.

`CERTIFICATE INTEGRITY ≠ PRODUCER AUTHENTICITY ≠ EVIDENCE-SOURCE TRUTH ≠ SCIENTIFIC VALIDITY`

`SELF-EVALUATION PASS ≠ INDEPENDENT ADOPTION`

## 7. Independent external evidence

If you are evaluating ReproCert from outside AETHER X and are willing to make the result public, preserve a link to your repository, CI run, certificate, or reproducible evaluation record.

The external-adoption program counts evidence only when it originates from or is confirmed by an independent repository or maintainer outside AETHER X. Stars, impressions, private praise, and AETHER X self-tests do not count as independent adoption evidence.

---

**Related tracking:** Issue #18 — Technical Evaluation Pack v1.
