"""Local, synthetic collision and control cases. Run with a ReproCert source root."""
from pathlib import Path
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile

import yaml

source = Path(sys.argv[1]).resolve()
paths = [source/'action.yml', *sorted((source/'src/reprocert').glob('*.py'))]
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def snapshot():
    return {str(p.relative_to(source)):[digest(p),p.stat().st_size] for p in paths}
record = {"harness": digest(Path(__file__)), "source":snapshot(), "environment":{"python":platform.python_version(), "platform":sys.platform, "non_root": os.geteuid()!=0, "pyyaml":yaml.__version__}, "tests":[]}
action = next(step['run'] for step in yaml.safe_load((source/'action.yml').read_text())['runs']['steps'] if step.get('id')=='result')
for mode in ["strict", "check-only", "claim", "distinct", "action", "action-distinct"]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        work = root/'work'
        work.mkdir()
        (work/'report.json').write_text('{"approved":true}')
        spec = {'working_directory':'work','command':['python','-c','from pathlib import Path; Path("called").touch()'],'checks':[{'id':'test','source':{'type':'json','path':'report.json','pointer':'/approved'},'op':'eq','expected':True}]}
        if mode != 'check-only':
            spec['evidence']=['report.json']
        claim = {'apiVersion':'reprocert.dev/v1','kind':'ReproducibilityClaim','metadata':{'id':'read-prior-report'},'spec':spec}
        (root/'claim.json').write_text(json.dumps(claim))
        originals = {file:digest(root/file) for file in ['work/report.json','claim.json']}
        control = mode.endswith('distinct')
        destination = 'report.json' if control else ('claim.json' if mode == 'claim' else 'work/report.json')
        env = {key:os.environ[key] for key in ('PATH','LANG','PYTHONPATH') if key in os.environ}
        env.update(HOME=str(root),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        env['PYTHONPATH']=str(source/'src')+os.pathsep+env.get('PYTHONPATH','')
        if mode.startswith('action'):
            argv = [sys.executable,'-c',action]
            env.update(REPROCERT_CLAIM='claim.json',REPROCERT_CERTIFICATE=destination,GITHUB_OUTPUT=str(root/'github-output'))
            description = ['python','-c','<action.yml result step>']
        else:
            argv = [sys.executable,'-m','reprocert','run','claim.json','--json','-o',destination]
            if mode != 'check-only':
                argv.extend(['--strict-outputs','--allow-static-input','report.json'])
            description = ['python',*argv[1:]]
        result = subprocess.run(argv,env=env,cwd=root,capture_output=True,text=True,timeout=20)
        entry = {"mode":mode,"argv":description, "destination":destination, "status":result.returncode, "expected":0 if control else "nonzero", "producer_ran":(work/'called').exists(), "claim_unchanged":digest(root/'claim.json')==originals['claim.json'], "input_unchanged":digest(work/'report.json')==originals['work/report.json'], "action_outputs_written":(root/'github-output').exists()}
        if result.stderr:
            entry['stderr']=result.stderr.replace(str(root),'$WORK')[:360]
        if result.returncode==0 and entry['claim_unchanged']:
            verify = [sys.executable,'-m','reprocert','verify',destination,'--claim','claim.json','--evidence-root','work','--json']
            verified = subprocess.run(verify,env=env,cwd=root,capture_output=True,text=True,timeout=20)
            entry['verification'] = {'argv':['python',*verify[1:]], 'exit':verified.returncode, 'status':json.loads(verified.stdout)['status']}
        if control:
            good = result.returncode==0 and entry['producer_ran'] and entry.get('verification',{}).get('exit')==0
        else:
            good = result.returncode!=0 and not entry['action_outputs_written'] and not entry['producer_ran']
        entry['result'] = 'PASS' if good and entry['input_unchanged'] and entry['claim_unchanged'] else 'FAIL'
        record['tests'].append(entry)
record['source_changed_during_tests'] = snapshot()!=record['source']
record['failed']=sum(item['result']=='FAIL' for item in record['tests'])
print(json.dumps(record,indent=2))
raise SystemExit(1 if record['failed'] or record['source_changed_during_tests'] else 0)
