#!/bin/bash
set -euo pipefail
root=$PWD
mkdir -p rc-promote-test
cp -a rc-work/. rc-promote-test/
cp -a rc-promote/. rc-promote-test/
cd rc-promote-test
python - <<'PY'
from pathlib import Path
import subprocess
import yaml
for f in ['.github/workflows/v1-public-consumer-qualification.yml','.github/workflows/technical-evaluation.yml']:
    file=yaml.safe_load(Path(f).read_text())
    for job, body in file["jobs"].items():
        for i, step in enumerate(body["steps"]):
            if step.get("shell")=="python":
                compile(step["run"], "script.py", "exec")
            elif "run" in step:
                subprocess.run(["bash","-n"], input=step["run"],text=True,check=True)
p=Path(".github/scripts/check_published_v1.py")
s = p.read_text().replace("0,  # TODO_RELEASE_ID_110", "1,  # offline fixture only")
for i, key in enumerate(["WHEEL_100","SDIST_100","WHEEL_110","SDIST_110"]):
    s=s.replace("TODO_"+key, "abcd"[i]*64)
p.write_text(s)
PY
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="$root/test-dependencies:$PWD/src"
python -m pytest -p no:cacheprovider tests/test_published_identity.py tests/test_v1_release_control.py tests/test_release_workflow.py
mkdir -p "$root/rc-promote-localbin"
printf '%s\n' '#!/bin/sh' 'exec python -m reprocert "$@"' > "$root/rc-promote-localbin/reprocert"
chmod +x "$root/rc-promote-localbin/reprocert"
export PATH="$root/rc-promote-localbin:$PATH"
python ../rc-promote-harness.py
