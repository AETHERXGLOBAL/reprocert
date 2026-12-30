"""Replay a controlled removal of one test line in a disposable copy only."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import shutil

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    dest = Path(tmp)
    for name in ("claim.yml", "check.py"):
        shutil.copyfile(root / name, dest / name)
    data = json.loads((root / "job.json").read_text())
    line = "test dropped_open_cannot_borrow_the_last_retained_sequence ... ok"
    data["lines"].remove(line)
    (dest / "job.json").write_text(json.dumps(data))
    cli = [sys.executable, *(["-S"] if sys.flags.no_site else []), "-m", "reprocert"]
    run = subprocess.run(cli + ["run", "claim.yml", "-o", "negative.json"], cwd=dest)
    cert = json.loads((dest / "negative.json").read_text())
    assert run.returncode == 1 and cert["verdict"] == "FAIL"
    assert cert["checks"][-1]["observed"] == 6
    print("Expected FAIL with only six matches. Exit", run.returncode, flush=True)
    subprocess.run(cli + ["verify", "negative.json", "--claim", "claim.yml",
                          "--evidence-root", "."], cwd=dest, check=True)
