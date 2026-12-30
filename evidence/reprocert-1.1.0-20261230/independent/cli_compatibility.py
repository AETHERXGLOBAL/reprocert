"""Scoped, offline, user-mode CLI assessment. Supply baseline and candidate source roots as positional args."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

import pytest
import yaml

BASE, CANDIDATE = [Path(root).resolve() for root in sys.argv[1:]]
assert sys.flags.optimize == 0
assert os.geteuid() != 0 and sys.platform == 'linux', 'Run as an ordinary Linux user'
sources = {"original": BASE, "candidate": CANDIDATE}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def files():
    paths = {}
    for label, root in sources.items():
        selected = sorted((root / 'src/reprocert').glob('*.py'))
        if label == 'candidate':
            selected.append(root / 'docs/RUN_OUTPUTS.md')
        for file in selected:
            paths[label + '/' + str(file.relative_to(root))] = [sha(file), file.stat().st_size]
    return paths

record = {"environment": {"python": platform.python_version(), "platform": sys.platform, "arch": platform.machine(), "non_root": True, "pytest": pytest.__version__, "pyyaml": yaml.__version__}, "harness": sha(Path(__file__)), "source_sha256_and_bytes": files(), "cases": []}

@contextmanager
def scenario(name):
    case = {"description": name, "commands": []}
    record["cases"].append(case)
    with tempfile.TemporaryDirectory() as td:
        try:
            yield Path(td)
        except Exception as e:
            case["result"] = "FAIL"
            case["exception"] = type(e).__name__ + ' ' + str(e).replace(td, '$WORK')
        else:
            case["result"] = "PASS"

def call(root, args, exit_expected, source="candidate"):
    executable = [sys.executable, "-m", "reprocert"]
    env = {key: os.environ[key] for key in ("PATH","LANG","PYTHONPATH") if key in os.environ}
    env.update(HOME=str(root), PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env['PYTHONPATH'] = str(sources[source] / "src") + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(executable + args, cwd=root, text=True, capture_output=True, env=env, timeout=20)
    log = {"source": source, "argv": ["python", "-m", "reprocert"] + args, "expected_exit": exit_expected, "actual_exit": result.returncode}
    record["cases"][-1]["commands"].append(log)
    if result.stderr:
        log["stderr"] = result.stderr.replace(str(root), "$WORK")[:512]
    if "--json" in args and result.stdout:
        obj = json.loads(result.stdout)
        for key in ("verdict", "status", "output_directory", "certificate_sha256"):
            if key in obj:
                log[key] = obj[key]
    assert result.returncode == exit_expected, f"expected exit {exit_expected}, observed {result.returncode}"
    return result

def verify(root, claim, cert, evidence='.', expected=0):
    return call(root, ['verify', cert, '--claim', claim, '--evidence-root', evidence, '--json'], expected)

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(path, raw):
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

def run(claim, cert, *args):
    return ['run', claim, '--json', '-o', cert, *args]

strict = ['--strict-outputs']
allow = '--allow-static-input'
with scenario("Identify the two imported CLI implementations") as root:
    for label, expected in [('original', '1.0.0'), ('candidate','1.1.0')]:
        assert call(root, ['--version'], 0, label).stdout.strip() == 'reprocert ' + expected

for profile, file in [('benchmark','benchmark.json'), ('pytest','reprocert-junit.xml')]:
    with scenario("Use the actual original " + profile + " template and preserve prior evidence") as root:
        call(root, ['init',profile], 0, 'original')
        if profile == 'benchmark':
            (root/'benchmark.py').write_text("from pathlib import Path\nPath('called').touch()\nPath('benchmark.json').write_text('{\"median_ms\":12}')\n")
        else:
            (root/'test_one.py').write_text("from pathlib import Path\ndef test_one():\n    Path('called').touch()\n")
        call(root, run('reprocert.yml','original.json'), 0, 'original')
        verify(root, 'reprocert.yml', 'original.json')
        (root/'called').unlink()
        prior = {name: sha(root/name) for name in [file,'reprocert.yml','original.json']}
        call(root, run('reprocert.yml','original.json', *strict), 2)
        assert all(sha(root/name)==digest for name,digest in prior.items())
        call(root, run('reprocert.yml','blocked.json'), 4)
        blocked = read(root/'blocked.json')
        assert blocked['run']['exit_code'] is None and blocked['evidence'] == blocked['checks'] == []
        assert not (root/'called').exists() and all(sha(root/name)==digest for name,digest in prior.items())
        verify(root, 'reprocert.yml','blocked.json')
        (root/file).unlink()
        call(root, run('reprocert.yml','clean.json'), 0)
        assert (root/'called').exists() and (root/file).is_file()
        verify(root, 'reprocert.yml','clean.json')

for api in ['v1', 'v1alpha1']:
    with scenario(api+" multi-file input, generated claim compatibility, exact Unicode allowlist, old bytes") as root:
        evidence = ['measurements 1.tsv','ملخص.json']
        (root/evidence[0]).write_bytes(b'1234')
        (root/evidence[1]).write_bytes(b'{"ok":true}')
        d = {'apiVersion':'reprocert.dev/'+api,'kind':'ReproducibilityClaim','metadata':{'id':'benchmark-threshold'}, 'spec':{'command':['python','-c',"from pathlib import Path; Path('called').touch()"], 'evidence':evidence,'checks':[{'id':'size','source':{'type':'file_size','path':evidence[0]},'op':'eq','expected':4},{'id':'summary','source':{'type':'json','path':evidence[1],'pointer':'/ok'},'op':'eq','expected':True}]}}
        write(root/'old.json',d)
        call(root, run('old.json','ref.json'), 0, 'original')
        verify(root,'old.json','ref.json')
        call(root, run('old.json','default.json'), 0)
        (root/'called').unlink()
        call(root, run('old.json','strict.json', *strict, allow, evidence[0]), 2)
        call(root, run('old.json','strict.json', *strict, allow, evidence[0], allow, './'+evidence[1]), 2)
        assert not (root/'called').exists() and not (root/'strict.json').exists()
        call(root, run('old.json','strict.json', *strict, allow, evidence[0], allow, evidence[1]), 0)
        results = [read(root/f) for f in ['ref.json','default.json','strict.json']]
        for item in results:
            assert 'output_directory' not in item['run']
            for field in ('verdict','claim','checks','evidence'):
                assert item[field] == results[0][field]
        verify(root,'old.json','strict.json')
        (root/evidence[0]).write_bytes(b'ABCD')
        verify(root,'old.json','strict.json',expected=1)

with scenario('Use the exact first benchmark recipe printed in RUN_OUTPUTS.md') as root:
    doc = (CANDIDATE/'docs/RUN_OUTPUTS.md').read_text()
    for extension, filename in [('json','input.json'), ('python','benchmark.py'), ('yaml','reprocert.yml')]:
        text = re.search(r'```'+extension+r'\n(.*?)\n```',doc,re.DOTALL)[1]
        (root/filename).write_text(text+'\n',encoding='utf-8')
    args = [*strict,allow,'input.json']
    call(root,['doctor',*args,'--json'],0)
    call(root,run('reprocert.yml','cert.json',*args),0)
    verify(root,'reprocert.yml','cert.json')
    original = sha(root/'cert.json')
    call(root,run('reprocert.yml','cert.json',*strict),2)
    assert sha(root/'cert.json') == original
    (root/'benchmark.json').write_bytes(b'{"median_ms":1}')
    (root/'benchmark.py').write_text('pass\n')
    call(root,run('reprocert.yml','paused.json',*args),3)
    assert [f["path"] for f in read(root/'paused.json')["evidence"]] == ['input.json']
    verify(root,'reprocert.yml','paused.json')
    verify(root,'reprocert.yml','cert.json')

with scenario("Actual nested pytest reports across failure and pass in same directory") as root:
    prior = root/'reports'/'nested junit.xml'
    prior.parent.mkdir()
    prior.write_text('<testsuite tests="1" errors="0" failures="0"/>')
    before = sha(prior)
    (root/'test_fixture.py').write_text('from pathlib import Path\ndef test_fixture():\n    assert Path("ready").exists()\n')
    seen = set()
    for name, code in [('failed.json',1),('passed.json',0)]:
        if code==0:
            (root/'ready').touch()
        call(root, ['pytest','--workdir','.','-o',name,'--junit','reports/nested junit.xml','--json','--','-q','test_fixture.py'],code)
        cert = read(root/name)
        assert cert['run']['exit_code'] == code
        directory = cert['run']['output_directory']
        assert directory not in seen
        seen.add(directory)
        assert cert['evidence'][0]['path'] == directory+'/reports/nested junit.xml'
        assert sha(prior)==before
    for file in ['failed.json','passed.json']:
        verify(root,'.reprocert-pytest-claim.json',file)

for status, expected in [(0,3),(9,4)]:
    with scenario("Unreadable output with producer exit "+str(status)+" must retain verdict and other evidence") as root:
        command = """import os
from pathlib import Path
directory = Path(os.environ['REPROCERT_OUTPUT_DIR'])
(directory/'visible.txt').write_text('valid')
p = directory/'produced.txt'
p.write_text('ok', encoding='utf-8')
p.chmod(0)
""" + f'raise SystemExit({status})'
        d={'apiVersion':'reprocert.dev/v1','kind':'ReproducibilityClaim','metadata':{'id':'read-test'},'spec':{'command':['python','-c',command], 'evidence':[{'output':'produced.txt'},{'output':'visible.txt'}],'checks':[{'id':'reads','source':{'type':'text','path':'produced.txt'},'op':'eq','expected':'ok'}]}}
        write(root/'claim.json',d)
        call(root,run('claim.json','certificate.json',*strict),expected)
        cert = read(root/'certificate.json')
        assert cert['verdict'] == ('ERROR' if status else 'INCONCLUSIVE')
        assert len(cert['evidence'])==1 and cert['evidence'][0]['path'].endswith('/visible.txt')
        assert cert['diagnostics']
        verify(root,'claim.json','certificate.json')

record["source_changed_during_tests"] = files() != record["source_sha256_and_bytes"]
record["failed"] = sum(case["result"]=="FAIL" for case in record["cases"])
record["invocations"] = sum(len(case["commands"]) for case in record["cases"])
print(json.dumps(record, indent=2, ensure_ascii=False))
raise SystemExit(1 if record["failed"] or record["source_changed_during_tests"] else 0)
