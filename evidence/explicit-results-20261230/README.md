# ReproCert · record a result only when the reporter provides one

30 December 2026 · AETHER X GLOBAL

[Public invitation](https://github.com/AETHERXGLOBAL/reprocert/issues/7) · [Prior review](https://github.com/AETHERXGLOBAL/reprocert/tree/71e804f432699971fb37498da1c15ccb4755e10d/evidence/independent-evaluation-20261230) · [Correction](https://github.com/AETHERXGLOBAL/reprocert/pull/51) · [Manifest](manifest.json)

The invitation was pinned and the issue chooser was opened without submitting a report. The blank issue dialog showed PASS for the claim and Verified for certificate verification before any input. Required text inputs now preserve a blank state and describe the accepted choices, including early termination. This change does not update release files.

[Observed results](record.json) include the intended negative control and the candidate result. [Initial integration](previous-push.json) records the preceding main workflow results. [Candidate checks](checks.json) records the hosted checks for this review.

## Reproduce

Run from this evidence directory with Python 3.12, PyYAML and assertions enabled. Provide trusted checkouts of the two exact commits below.

| Checkout | Commit | Expected local exit |
| --- | --- | --- |
| Before | [0d40621f259f3e469f066445fd591b2b7b1671de](https://github.com/AETHERXGLOBAL/reprocert/tree/0d40621f259f3e469f066445fd591b2b7b1671de) | 1 (preselected outcome) |
| Change | [7dd04ce1942e75575e66d505e6628bb5a00fe032](https://github.com/AETHERXGLOBAL/reprocert/tree/7dd04ce1942e75575e66d505e6628bb5a00fe032) | 0 |

```sh
python3 explicit-check.py reprocert /path/to/checkout
```

The assertion checks for required input fields without a preset value, option list or placeholder. It also checks routing, required declarations and early-stop guidance. The hosted results are structured records with job IDs. No private reports or raw user data are retained. The manifest covers the other files in this Git evidence directory.
