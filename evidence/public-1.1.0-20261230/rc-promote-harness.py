from pathlib import Path
import os, sys, subprocess, tempfile, yaml, shutil, runpy
public = yaml.safe_load(Path('.github/workflows/v1-public-consumer-qualification.yml').read_text())["jobs"]
evaluator = yaml.safe_load(Path('.github/workflows/technical-evaluation.yml').read_text())["jobs"]["public-evaluator-path"]["steps"]
local = yaml.safe_load(Path('action.yml').read_text())["runs"]["steps"]
def execute(root,step, **env):
    print("Local fixture", step["name"], flush=True)
    py=step.get("shell")=="python"
    cmd=[sys.executable,"-c"] if py else ['bash','-e','-c']
    subprocess.run([*cmd,step["run"]], env={**os.environ,**env}, cwd=root,check=True,timeout=80)
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    matrix = public["public-pypi-matrix"]["steps"]
    execute(root,matrix[5],PACKAGE_VERSION='1.1.0')
    execute(root,matrix[6])
    pinned=public["public-pinned-action"]["steps"]
    execute(root,pinned[0])
    output=str(root/'output.txt')
    def action(check_step, claim, cert):
        execute(root,local[2],GITHUB_OUTPUT=output,REPROCERT_CLAIM=claim,REPROCERT_CERTIFICATE=cert)
        vals=dict(line.split('=',1) for line in Path(output).read_text().splitlines())
        execute(root,local[3], REPROCERT_VERDICT=vals["verdict"])
        execute(root,check_step,ACTION_VERDICT=vals["verdict"],ACTION_CERTIFICATE=cert,ACTION_DIGEST=vals["certificate_digest"])
    action(pinned[2], 'claim.yml','action.json')
    shutil.copytree('examples/basic', root/'examples/basic')
    (root/'.github/scripts').mkdir(parents=True)
    guard=Path(".github/scripts/check_published_v1.py").read_text()
    (root/'.github/scripts/check_published_v1.py').write_text(guard.replace('CHANNEL_VERSION = "1.0.0"','CHANNEL_VERSION = "1.1.0"'))
    action(public["public-v1-action"]["steps"][2], 'examples/basic/claim.yml', 'v1-public-action-certificate.json')
    (root/'test_demo.py').write_text('def test_demo(): assert True\n')
    execute(root,evaluator[3])
    execute(root,evaluator[4],RELEASE_VERSION='1.1.0',GITHUB_OUTPUT=output)
    execute(root,evaluator[5])
    print("LOCAL PYTHON 3.12 SOURCE SIMULATION COMPLETE")
legacy = Path("../repro-review").resolve()
os.environ["PYTHONPATH"] = f'{legacy}/src:' + os.environ["PYTHONPATH"]
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    matrix=public["public-pypi-matrix"]["steps"]
    execute(root,matrix[5],PACKAGE_VERSION='1.0.0')
    shutil.copytree('examples/basic', root/'examples/basic')
    (root/'.github/scripts').mkdir(parents=True)
    shutil.copyfile(".github/scripts/check_published_v1.py", root/'.github/scripts/check_published_v1.py')
    channel = public["public-v1-action"]["steps"]
    claim=channel[1]["with"]["claim"]
    cert=channel[1]["with"]["certificate"]
    output=str(root/'output.txt')
    local = yaml.safe_load((legacy/'action.yml').read_text())["runs"]["steps"]
    local[2]["run"]=local[2]["run"].replace('${{ inputs.claim }}',claim).replace('${{ inputs.certificate }}',cert)
    for step in local[2:]: execute(root,step,GITHUB_OUTPUT=output,REPROCERT_CERTIFICATE=cert)
    vals=dict(line.split('=',1) for line in Path(output).read_text().splitlines())
    execute(root,channel[2],ACTION_VERDICT=vals["verdict"],ACTION_CERTIFICATE=cert,ACTION_DIGEST=vals["certificate_digest"])
    (root/'test_demo.py').write_text('def test_demo(): assert True\n')
    execute(root,evaluator[3])
    execute(root,evaluator[4],RELEASE_VERSION='1.0.0',GITHUB_OUTPUT=output)
    execute(root,evaluator[5])
    print("LOCAL PYTHON 3.12 LEGACY SOURCE SIMULATION COMPLETE")
