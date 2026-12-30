"""Run with Python 3.11+ and ReproCert installed. No network or project required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def invoke(directory, expected_code, *args):
    result = subprocess.run(
        [sys.executable, "-m", "reprocert", *args],
        cwd=directory, capture_output=True, text=True, timeout=45,
    )
    if result.returncode != expected_code:
        raise SystemExit(result.stdout + result.stderr + f"Unexpected exit {result.returncode}")
    return result.stdout


def main():
    with tempfile.TemporaryDirectory(prefix="reprocert-demo-") as root:
        print(invoke(root, 0, "--version").strip())
        for count, verdict, code in [(3, "PASS", 0), (4, "FAIL", 1)]:
            # Each scenario starts empty, including when run with 1.0.0.
            folder = Path(root, verdict)
            folder.mkdir()
            claim = {
                "apiVersion": "reprocert.dev/v1",
                "kind": "ReproducibilityClaim",
                "metadata": {"id": "record-count"},
                "spec": {
                    "command": [
                        sys.executable, "-c",
                        "from pathlib import Path; import json; "
                        "rows = ['alpha', 'beta', 'gamma']; "
                        "Path('report.json').write_text(json.dumps({'count': len(rows)}))",
                    ],
                    "evidence": ["report.json"],
                    "checks": [{
                        "id": "rows", "op": "eq", "expected": count,
                        "source": {"type": "json", "path": "report.json", "pointer": "/count"},
                    }],
                },
            }
            (folder / "claim.json").write_text(json.dumps(claim), encoding="utf-8")
            invoke(folder, code, "run", "claim.json", "-o", "certificate.json")
            record = json.loads((folder / "certificate.json").read_text(encoding="utf-8"))
            if record["verdict"] != verdict or record["checks"][0]["observed"] != 3:
                raise SystemExit("Unexpected verdict or record count")
            verify = ("verify", "certificate.json", "--claim", "claim.json", "--evidence-root", ".")
            invoke(folder, 0, *verify)
            print(f"Expected {count} rows | observed 3 | verdict {verdict} | certificate verified")
            if verdict == "PASS":
                (folder / "report.json").write_text('{"count": 99}', encoding="utf-8")
                invoke(folder, 1, *verify)
                print("Edited report | verification rejected")


if __name__ == "__main__":
    main()
