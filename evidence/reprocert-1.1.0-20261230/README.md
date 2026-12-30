# ReproCert 1.1.0 · Source qualification

30 December 2026 · [PR #47](https://github.com/AETHERXGLOBAL/reprocert/pull/47) · [source](https://github.com/AETHERXGLOBAL/reprocert/tree/2db25b259bc8d3077f2848ae8734a8590a764786) · [earlier evidence](https://github.com/AETHERXGLOBAL/reprocert/tree/8674d30e9749f2e6fa379f1cd788066005caae43/evidence/run-outputs-20261230)

**Integration result** — 10 pull request workflows and 74 jobs succeeded. The published 1.0.0 package and stable Action were checked separately from the 1.1.0 source. This is an internal qualification record. No registry publication is implied.

| Evidence | Outcome |
| --- | --- |
| [Source matrix and distributions](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52704113588) | Ubuntu and macOS each passed 103 tests for every Python version from 3.11 through 3.14. Windows passed 101 with two POSIX skips per version. The wheel and source archive both passed the example. Their observed build digests are in [job extracts](jobs.json). |
| [Released consumer matrix](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52704113495) | All 12 public PyPI combinations ran the example and rejected edited evidence. The public v1 Action and initial tag/branch identity also passed. |
| [Two-way compatibility](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52704113588/job/163110299937) | The wheel and source archive read an original 1.0.0 command certificate without changing it or the claim. The 1.0.0 reader accepted a 1.1.0 certificate for that shared command claim. New output syntax requires 1.1.0. |
| [Container](https://github.com/AETHERXGLOBAL/reprocert/actions/runs/52704113520/job/163110299494) | The original profile passed. Two identical newly written reports passed. An absent report returned INCONCLUSIVE (3) despite an old root file. All three certificates verified. |
| [Local suite](local-pytest.log) · [demo](demo.log) | 103 tests passed on Linux Python 3.12.16. Both local commands exited 0. Edited evidence was rejected. A false check retained its FAIL verdict with a consistent certificate. |

## Independent internal checks

- The [compatibility script](independent/cli_compatibility.py) exercised nine scenarios across 49 CLI calls. [All cases passed](independent/compatibility.json). The local base was the original main source, distinct from the public PyPI replay above. On an intermediate build an unreadable result returned a CLI error without a certificate. The fixed runner preserves other evidence. A successful producer with an unreadable required file yields INCONCLUSIVE (3). An unexpected producer exit retains ERROR (4).
- The [destination script](independent/output_destination.py) found [four failures on an intermediate working copy](independent/destination-before.json), exit 1. A certificate could overwrite an input or the claim. [After correction](independent/destination-after.json), all six cases passed, exit 0. Four conflicts stopped before execution with exit 2 and preserved inputs. Two matching basenames in different directories succeeded.
- The scoped static review found no outstanding integration blocker. The CLI checks destinations before execution and before saving. The Action checks the final destination, and the native pytest adapter replaces its own claim via a staged file. The generated workflow disables persisted checkout credentials. Artifact upload requires deliberate opt-in using `REPROCERT_UPLOAD_EVIDENCE`. Review all data first.

## Cross-project replay

The [ExecSurface 1.0.1 record](https://github.com/AETHERXGLOBAL/execsurface/tree/97b8971fd0d3c25aaa3e4ed43d5755b931b4f58b/evidence/execsurface-1.0.1-20261230) contains a public Rust job extract. The [positive fixture](paired/positive) checked the head, job, job conclusion, and ten named successful integration tests. It passed with exit 0. The [deliberately edited copy](paired/negative) lacks one descriptor-reuse result. It failed with exit 1. Both verifications returned 0 because each record describes its outcome faithfully. No producer authentication or external workload reproduction follows from this replay.

## Reproduction and limits

Use a clean checkout of this evidence commit, with Python 3.11–3.14 and the project dependencies. The independent scripts run as an ordinary non-root Linux user. Set BASE to a checkout of `3b59fd756220d8d39eb801977ad1c60ee1072f8f`. Install dev dependencies in a fresh virtual environment. The local run used source-staged pytest 8.3.4, pluggy 1.5.0, iniconfig 2.0.0 and PyYAML 6.0.3. GitHub installed its dependencies separately.

```bash
python -m pip install -e ".[dev]"
python -m pytest -p no:cacheprovider --tb=short -rA
python examples/try_reprocert.py
E=evidence/reprocert-1.1.0-20261230
python "$E/independent/cli_compatibility.py" "$BASE" .
python "$E/independent/output_destination.py" .
for mode in positive negative; do
  (cd "$E/paired/$mode" &&
   python -m reprocert verify certificate.json --claim claim.yml --evidence-root .) || exit 1
done
```

To regenerate each control in its own temporary copy use `python -m reprocert run claim.yml --strict-outputs --allow-static-input check.py --allow-static-input job.json -o new.json`. Keep the expected negative exit separate from verification.

[Migration guide](https://github.com/AETHERXGLOBAL/reprocert/blob/2db25b259bc8d3077f2848ae8734a8590a764786/docs/RUN_OUTPUTS.md) · [compatibility](https://github.com/AETHERXGLOBAL/reprocert/blob/2db25b259bc8d3077f2848ae8734a8590a764786/docs/COMPATIBILITY.md). String paths keep their input meaning by default. Opt-in strict checks are scoped to doctor and run. Configure suite report paths separately. Preserve each pytest claim in an isolated workspace. Existing consumers of fixed JUnit file paths need migration. The 1.0.0 Action cannot run the new output declarations. Roll back with a reviewed revert and compatible claims in a fresh workspace. A new directory does not attest measurement origin or protect against a hostile writer.

[CI history](ci-history.json) retains job conclusions and skipped steps. The [inventory](manifest.json) lists size, SHA-256 and Git blob identifiers for the 42 changed files and retained evidence, excluding itself. Tested source `2db25b259bc8d3077f2848ae8734a8590a764786` had tree `d21b3186e0fa55d8ab6edab824b9a02151838e4b`, equal to the test merge tree. Retain this public, sanitized evidence branch and earlier record with the PR independently of runner log expiry. Excerpts omit timestamps and normalize temporary paths. The existing main branch demo may attest a reference certificate. Package release still requires a separate published GitHub release at the current main commit.
