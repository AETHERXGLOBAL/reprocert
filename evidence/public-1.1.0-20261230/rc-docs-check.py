from pathlib import Path
import yaml,json,os,re,tempfile,subprocess,sys,shutil
base=Path.cwd()
docs=base/"rc-docs"
repo=base/"rc-docs-test"
env={**os.environ,"PYTHONPATH":str(base/"test-dependencies")+":"+str(repo/"src"),"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PYTHONDONTWRITEBYTECODE":"1","PATH":str(base/"rc-promote-localbin")+":"+os.environ["PATH"]}
def blocks(file,kind):
    return re.findall(r"^`{3}"+kind+r"\n(.*?)^`{3}",(docs/file).read_text(),re.S|re.M)
def run(root,cmd,status=0):
    proc=subprocess.run(["bash","-euo","pipefail","-c",cmd],text=True,cwd=root,env=env,capture_output=True,timeout=70)
    print('command',cmd,'expected',status,'actual',proc.returncode,flush=True)
    print(proc.stdout,proc.stderr,flush=True)
    assert proc.returncode==status
    return proc.stdout
def tmp():
    return Path(tempfile.mkdtemp(dir=root))
seen=0
for file in docs.rglob("*.md"):
    s=file.read_text()
    assert s.count('```')%2==0 and s.count('~~~')%2==0, file
    for href in re.findall(r'\]\(([^)]+)\)',s):
        if href.startswith(("https://","http://")): continue
        path,sep,slug=href.partition("#")
        resolved=((repo/file.relative_to(docs)).parent/path).resolve()
        if not path: resolved=repo/file.relative_to(docs)
        if resolved.name in ("LICENSE","ROADMAP.md"): continue
        assert resolved.exists(),(file,resolved)
        if slug:
            headers=re.findall(r"^#+ (.*)$",resolved.read_text(),re.M)
            slugs=[re.sub(r"[^\w\- ]","",title.lower()).replace(" ","-") for title in headers]
            assert slug in slugs,(slug,slugs)
        seen+=1
print("Valid local Markdown destinations",seen,flush=True)
for file in docs.rglob("*.md"):
    for block in blocks(file,"yaml"):
        yaml.safe_load(block)
print("All fenced YAML parses",flush=True)
readme=blocks("README.md","sh")
quick=blocks("docs/QUICKSTART_5_MIN.md","sh")
integration=blocks("docs/INTEGRATION_GUIDE.md","sh")
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    for block in (readme[0],integration[0]):
        assert block.startswith('python -m pip install "aetherx-reprocert==1.1.0"')
        result=run(tmp(),block.split("\n",1)[1])
        assert "ReproCert verdict: PASS" in result and "Certificate verification: PASS" in result
    cwd=tmp()
    assert run(cwd,quick[0].split("\n",1)[1]).strip()=="reprocert 1.1.0"
    run(cwd,quick[1])
    cwd=cwd/"reprocert-demo"
    result=run(cwd,quick[2])
    assert "ReproCert verdict: PASS" in result and "Certificate verification: PASS" in result
    claim=cwd/'reprocert.yml'
    claim.write_text(claim.read_text().replace("expected: REPROCERT_OK","expected: SOMETHING_ELSE"))
    a,b=quick[3].strip().splitlines()
    assert "ReproCert verdict: FAIL" in run(cwd,a,1)
    assert "Certificate verification: PASS" in run(cwd,b)
    run(cwd,'reprocert verify certificate.json --claim reprocert.yml --evidence-root .',1)
    proj=tmp()
    shutil.copyfile(repo/'examples/pytest-native/test_sample.py',proj/'test_sample.py')
    assert "Certificate verification: PASS" in run(proj,readme[1])
    assert "Edited report | verification rejected" in run(repo,"python examples/try_reprocert.py")
    files="docs/RUN_OUTPUTS.md"
    target=tmp()
    assert yaml.safe_load(blocks(files,"yaml")[0])==yaml.safe_load(blocks("README.md","yaml")[0])
    for format,name in (("json","input.json"),("python","benchmark.py"),("yaml","reprocert.yml")):
        (target/name).write_text(blocks(files,format)[0])
    example=next(block for block in blocks(files,"sh") if "--allow-static-input" in block)
    assert "Certificate verification: PASS" in run(target,example)
    (target/'benchmark.py').write_text("pass\n")
    (target/'benchmark.json').write_text('{"median_ms":1}')
    assert "ReproCert verdict: INCONCLUSIVE" in run(target,example.strip().splitlines()[1],3)
    assert "Certificate verification: PASS" in run(target,example.strip().splitlines()[-1])
    run(target,"reprocert run reprocert.yml --strict-outputs -o refused.json",2)
    assert not (target/"refused.json").exists()
print("ALL LOCAL DOCUMENTATION EXAMPLES PASSED")
