# ReproCert evidence freshness

30 December 2026 · [Draft PR #47](https://github.com/AETHERXGLOBAL/reprocert/pull/47) · [Source under test](https://github.com/AETHERXGLOBAL/reprocert/tree/ce6907bf69e4af6898f67f32fb4749e1d736af0e) · [Migration guide](https://github.com/AETHERXGLOBAL/reprocert/blob/ce6907bf69e4af6898f67f32fb4749e1d736af0e/docs/RUN_OUTPUTS.md)

**Result** — 8 of 8 pull request workflows succeeded, covering 59 of 59 jobs. The benchmark and pytest profiles now distinguish newly written outputs from inputs that may predate the run. The published 1.0.0 distribution and stable Action remain unchanged. This is candidate evidence for review.

## Findings

| Observation | Evidence |
| --- | --- |
| The base accepted an old 500 ms benchmark on a skipped run. It could also reuse old passing JUnit data after pytest returned 1 without fresh XML. Four candidate regression tests failed on the base, including malformed verification and legacy template checks. | [Base log](local/baseline.txt) · [test source](https://github.com/AETHERXGLOBAL/reprocert/blob/ce6907bf69e4af6898f67f32fb4749e1d736af0e/tests/test_freshness_contract.py) |
| All 80 local tests passed. A missing required output after an accepted exit yields INCONCLUSIVE (3). A new file with identical bytes still passes (0). An over-limit result fails (1) and execution errors remain ERROR (4). | [Local final log](local/final-suite.txt) · [exit values and scope](outcomes.json) |
| Python 3.11 through 3.14 passed the 12 source matrix jobs. Ubuntu and macOS each ran 80 tests per version. Windows ran 78 with two POSIX container checks skipped per version. | [Per-job results](matrix.json) · [final source gate](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52701366992) |
| Docker on Ubuntu passed the original profile. With an old root file held constant the next two runs wrote identical new bytes to distinct directories and passed. The third produced nothing and returned INCONCLUSIVE. All three certificates verified. | [Hardened container job](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52701367015/job/163101318304) · [selected lines](selected-jobs.json) |
| A fresh Action certificate is staged before export. Tests cover a prior passing destination and a failed invocation. Public evaluation pairs the published runner with the tests at its release revision. | [Action tests](https://github.com/AETHERXGLOBAL/reprocert/blob/ce6907bf69e4af6898f67f32fb4749e1d736af0e/tests/test_action_freshness.py) · [CI](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52701367015) · [public evaluation](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52701366999) |

## Cross-project replay and negative control

The supplied [ExecSurface public job extract](https://github.com/AETHERXGLOBAL/execsurface/blob/1bd18f75940d6f34f494445360128a5a321bb4ef/evidence/anonymous-open-v1-20261230/observer-job.json) comes from [job 163098388230](https://github.com/AETHERXGLOBAL/execsurface/actions/runs/52700476946/job/163098388230). Its SHA-256 is `cb7d201dff1c84b1140a8d3aef454a3a6acc69cad28c453a1c6148302f3a6817`. The claim checks the stated head, job ID, outcome and seven distinct named successful integration tests. The producer writes a new observations file for each run.

- [Positive replay](pilot-final/verification.log) against `ce6907bf69e4af6898f67f32fb4749e1d736af0e` matched all seven. See [certificate](pilot-final/certificate.json), [claim](pilot-final/claim.yml) and [producer](pilot-final/check.py).
- [Controlled removal](pilot-control/verification.log) omitted the dropped-entry result in a separate **deliberately edited** copy. This matched six and produced a [FAIL certificate](pilot-control/certificate.json). Verification succeeded because the recorded failure and its evidence agree. Never use this edited fixture as an original CI log.
- [Earlier run](pilot/verification.log) used `1113ce77bcc6c1f809a36bbbca9c34f48665a84f`. Each positive run also exercised a temporary [negative replay](pilot-final/negative.py) and retained its log.

These checks replay supplied evidence. They do not rerun ptrace, establish origin, measure performance or confer approval. The candidate still reports its package version as 1.0.0. Use the pinned Git revision to identify the candidate.

## Reproduction

Use a clean checkout of the evidence commit, with its parent source at `ce6907bf69e4af6898f67f32fb4749e1d736af0e`, and a fresh environment containing the project and test dependencies. Run from the repository root. Use a disposable directory when generating new results.

```sh
python -m pytest -p no:cacheprovider --tb=short -rA
export PYTHONPATH="$PWD/src"
for sample in pilot-final pilot-control; do
  (cd evidence/run-outputs-20261230/"$sample" &&
    python -m reprocert verify certificate.json --claim claim.yml --evidence-root .) || exit 1
done
(cd evidence/run-outputs-20261230/pilot-final && python negative.py)
```

To reproduce the baseline failures, run only the candidate's `tests/test_freshness_contract.py` with the Python import path set to the base checkout's `src` and without a candidate installation taking precedence. Local tests ran on Linux Python 3.12.16 with pytest 8.3.4, pluggy 1.5.0 and iniconfig 2.0.0 staged from their source tags with generated version constants supplied locally. Plugin autoload was disabled. GitHub Actions independently installed its dependencies. The offline replay used a minimal environment, the candidate source and PyYAML 6.0.3.

## History and limits

The [first attempt](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52700230069) encountered three pre-release gates requiring stable v1 to be absent. The next revision replaced the obsolete assertions with read-only checks of fixed release identity, both stable refs, GitHub publication, available PyPI wheel and source distribution, protected branches and three active repository rulesets. [Live check](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52701367043) passed. This check does not attest artifact bytes or every individual ruleset condition. The final revision added the live Docker controls and a current Python path API where available. The observed test merge `cb2f3071d9c343a014599a08374fe640e69ab09d` matched the complete candidate tree against base `3b59fd756220d8d39eb801977ad1c60ee1072f8f`.

[CI history](ci-history.json) records the workflows and jobs, including failures and skipped steps across three PR heads. [Local logs](local) include exploratory samples from before the final regression set. The paired base and final logs above are the comparison of record. Temporary paths have been normalized. [Manifest](manifest.json) records Git blob IDs, SHA-256 and sizes for the 28 changed files and the retained evidence other than the manifest itself. Retain this public, sanitized branch and use the evidence commit linked from the PR. Hosted runner logs may expire.

A custom string path still means input. Migrate producers and declared outputs together. An exact legacy benchmark or pytest scaffold with an existing report stops with ERROR before launch. Keep a separate certificate destination for each concurrent run and preserve the evidence paths. The output directory prevents accidental reuse. It cannot stop a producer copying older measurements or authenticate the producer. A rollback requires compatible claims and a clean workspace.
