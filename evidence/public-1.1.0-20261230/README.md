# ReproCert 1.1.0 public release record

30 December 2026 · AETHER X GLOBAL

[GitHub Release](https://github.com/AETHERXGLOBAL/reprocert/releases/tag/v1.1.0) · [Python package](https://pypi.org/project/aetherx-reprocert/1.1.0/) · [Original source evidence](https://github.com/AETHERXGLOBAL/reprocert/tree/14238d8892bb34773243466e3dab59298ce1ef1b/evidence/reprocert-1.1.0-20261230) · [Release verification](https://github.com/AETHERXGLOBAL/reprocert/pull/48) · [Documentation](https://github.com/AETHERXGLOBAL/reprocert/pull/49)

The release uses the exact reviewed #47 merge. All 115 files matched its reviewed tree. Identity, version, protected tags and successful main checks were confirmed before publication. The release job built and published the wheel and source package using the configured trusted publisher. The distribution verifier checked exact digests and package identity before running claims.

| Stage | Workflows | Jobs | Result |
| --- | ---: | ---: | --- |
| Final package source on main | 6 | 32 | Passed |
| Pre-promotion consumer qualification | 8 | 76 | Passed on retry |
| Post-promotion consumer qualification | 8 | 76 | Passed on retry |
| Verification merge on main | 3 | 29 | Passed |
| Documentation PR | 7 | 59 | Passed |
| Documentation merge on main | 4 | 30 | Passed |

Counts refer to workflow jobs. GitHub also reports analysis checks. The release workflow and its two jobs are separate. See the numbered CI records for identities and links. Two individual Ubuntu jobs initially saw an older PyPI index. Both passed on the same commit and required hash when retried. See `index-failures.json`. Public tests cover the new wheel across Linux, macOS and Windows on Python 3.11 through 3.14. Ubuntu also verified the source package, a historical wheel, the pinned Action and the moving channel. The fast-forward did not modify the immutable release.

The public demonstration intentionally verifies PASS and FAIL and rejects a changed report. A missing required output can yield INCONCLUSIVE. Verification of that outcome can pass. These observations establish consistency for supplied inputs. They cannot authenticate the producer or exclude copying earlier measurements into a new output. The immutable bundled README includes the earlier 1.0.0 command. Use the current guide or the exact command below.

## Replay

Use a clean Python environment and the tagged source for the example. The public instructions in the current README can also be run without a checkout.

```sh
python -m pip install "aetherx-reprocert==1.1.0"
python examples/try_reprocert.py
```

The CI files link the authoritative hosted runs. Selected lines omit runner setup and timestamps. The retained local scripts are auxiliary, run in disposable directories with Python 3.12, pytest, PyYAML, Bash and a trusted checkout. For local harness replay, put the #47 merge in `rc-work`, the #48 pre-promotion tree in `rc-promote` and the v1.0.0 source in `repro-review`. Copy the harness scripts here into their parent and run `bash rc-promote-harness.sh`. Use `python rc-promote-pip-check.py` only for synthetic-index validation. The initial local fixture observed changing test pins and failed. The isolated replay verifies both archive formats and rejects an intentionally wrong hash. The workspace prefix was removed from the traceback. This simulation is separate from the public installs.

For the documentation checks, use the #49 tree in `rc-docs-test`, the changed Markdown files at matching paths in `rc-docs` and the CLI wrapper from the harness. Run `python rc-docs-check.py`. The 79-link local check preceded the final status note. Both local full-suite logs used `python -m pytest -p no:cacheprovider`. The hosted jobs verify the submitted snapshots.

Each changed file and evidence artifact has an independent byte count, SHA-256 and Git blob ID in the manifest. No external review or adoption is claimed.
