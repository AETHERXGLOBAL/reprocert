# ReproCert 1.1.0 in five minutes

Run the first example locally. It needs Python 3.11–3.14 and access to PyPI for installation. No checkout, account, API key or hosted ReproCert service is required.

## 1. Install the release

Start in a fresh virtual environment. If you need one, run `python -m venv .venv` and activate it with `. .venv/bin/activate` on Linux or macOS, or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell.

```sh
python -m pip install "aetherx-reprocert==1.1.0"
reprocert --version
```

Expect `reprocert 1.1.0`. [GitHub release](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0) · [PyPI files](https://pypi.org/project/aetherx-reprocert/1.1.0/#files)

## 2. Create a small claim

```sh
mkdir reprocert-demo
cd reprocert-demo
reprocert init command
reprocert doctor --strict-outputs
```

Open `reprocert.yml`. It runs a Python command and checks for `REPROCERT_OK` on standard output. Review any command before running it. `doctor` checks readiness and declarations without executing the claim. Git and Docker are optional for this example.

## 3. Run and verify

```sh
reprocert run reprocert.yml --strict-outputs -o certificate.json
reprocert verify certificate.json --claim reprocert.yml --evidence-root .
reprocert inspect certificate.json --json
```

The command prints the marker, so the verdict is `PASS`. Verification checks the recorded result against the claim. It does not rerun the command.

## 4. Record a failure

In `reprocert.yml`, change only `expected: REPROCERT_OK` to `expected: SOMETHING_ELSE`. Leave the command unchanged. Run these commands separately because the first should exit with code 1.

```sh
reprocert run reprocert.yml --strict-outputs -o failed.json
reprocert verify failed.json --claim reprocert.yml --evidence-root .
```

Expect a `FAIL` verdict and successful verification of the failure. The first certificate still corresponds to the original claim. Keep the matching claim and evidence with each certificate.

## 5. Choose a project workflow

Go to your project root. Pick one path.

| Goal | Command | Preparation |
| --- | --- | --- |
| Record an existing pytest suite | `reprocert pytest --workdir . -o pytest-certificate.json -- -q` | Install pytest and project dependencies |
| Generate a pytest claim and workflow | `reprocert init pytest --github-actions` | Review the generated dependency installation step |
| Measure a benchmark | `reprocert init benchmark` | Supply a producer that writes `benchmark.json` under `REPROCERT_OUTPUT_DIR` |
| Check another command | `reprocert init command --github-actions` | Replace the command and expected marker |

The generated workflow follows `AETHERXGLOBAL/reprocert@v1`. To pin the exact release, see the [integration guide](INTEGRATION_GUIDE.md#github-action). `init` refuses to overwrite existing generated files unless you explicitly use `--force`.

For generated files, declare `output` entries and retain each path listed in the certificate. A plain string can refer to a file left over from an earlier run. See the [working benchmark and migration example](RUN_OUTPUTS.md) and [pytest adapter](PYTEST.md).
