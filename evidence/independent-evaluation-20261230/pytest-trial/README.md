# ReproCert 1.1.0 pytest trial

AETHER X GLOBAL repeated its local synthetic check to capture [the command log and results](results.json). The [replay script](replay.py) exited 0 on Linux x86_64 with Python 3.12.16, pytest 8.3.4 and PyYAML 6.0.3. All 12 checks passed. Pytest plugin autoload was disabled.

| Fixture | pytest and adapter exit | Verdict | Verification exit | Verification after appending one LF to XML |
| --- | --- | --- | --- | --- |
| One passing assertion | 0 | PASS | 0 | 1, evidence digest mismatch |
| One failing assertion | 1 | FAIL | 0 | 1, evidence digest mismatch |

The adapter used two distinct report directories. Both original records verified, including the failed test. Only the evidence check failed after each edit. Each certificate records what the test reported. Verification cannot establish producer identity or test completeness.

## Reproduce

The [v1.1.0 source](https://github.com/AETHERXGLOBAL/reprocert/tree/e308e98bd07e577870f78ee968205047ad256516/src/reprocert) supplied all 19 Python modules. Their Git blob IDs matched the tagged files. The script recomputes the package tree ID from those files and checks the CLI version before exercising the fixture. This run used local source and existing dependencies. It did not test a PyPI installation, a GitHub Action or an external user's project.

Run these commands from the directory containing the script, using Python 3.12 in a POSIX shell.

```sh
set -e
git clone --depth 1 --branch v1.1.0 https://github.com/AETHERXGLOBAL/reprocert.git source
test "$(git -C source rev-parse HEAD)" = e308e98bd07e577870f78ee968205047ad256516
python -m venv .venv
. .venv/bin/activate
python -m pip install pytest==8.3.4 PyYAML==6.0.3
PYTHONPATH="$PWD/source/src" python replay.py > replay-results.json
```

Compare the checks and exit codes. Timestamps, paths and digests vary. The log records the interpreter as `python` and preserves the CLI output and exit codes. Retain this public synthetic record and its script in Git. Temporary claims, certificates and XML files can include local paths and host details, so the script removes them after each replay.
