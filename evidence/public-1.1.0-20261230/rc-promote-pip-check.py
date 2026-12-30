"""Only for local validation of workflow mechanics against synthetic, temporary files."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import yaml

step = yaml.safe_load(Path("rc-promote/.github/workflows/v1-public-consumer-qualification.yml").read_text())["jobs"]["public-pypi-matrix"]["steps"]
with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    env=root/"venv"
    subprocess.run([sys.executable,"-m","venv",str(env)],check=True)
    py=env/"bin"/"python"
    idx=root/"simple"/"aetherx-reprocert"
    idx.mkdir(parents=True)
    src=root/"aetherx_reprocert-1.1.0"
    src.mkdir()
    (src/"pyproject.toml").write_text('[build-system]\nrequires = []\nbuild-backend="mock"\nbackend-path=["."]\n')
    (src/"mock.py").write_text('''from pathlib import Path
from zipfile import ZipFile

def build_wheel(wheel_directory,config_settings=None,metadata_directory=None):
    name="aetherx_reprocert-1.1.0-py3-none-any.whl"
    info="aetherx_reprocert-1.1.0.dist-info/"
    with ZipFile(Path(wheel_directory)/name, "w") as z:
        z.writestr("reprocert/__init__.py", "__version__='1.1.0'")
        z.writestr(info+"METADATA","Metadata-Version: 2.1\\nName: aetherx-reprocert\\nVersion: 1.1.0\\n")
        z.writestr(info+"WHEEL","Wheel-Version: 1.0\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n")
        z.writestr(info+"RECORD","".join(f"{file},,\\n" for file in z.namelist()+[info+"RECORD"]))
    return name
''')
    sys.path.insert(0,str(src))
    import mock
    wheel=idx/mock.build_wheel(idx)
    archive=idx/"aetherx_reprocert-1.1.0.tar.gz"
    with tarfile.open(archive,"w:gz") as t: t.add(src,arcname=src.name)
    (idx/"index.html").write_text(''.join(f'<a href="{f.name}">{f.name}</a>' for f in (wheel,archive)))
    for kind,file in (("bdist_wheel",wheel),("sdist",archive),("bdist_wheel",None)):
        path=root/("tamper" if file is None else kind)
        subpath=path/".github"/"scripts"
        subpath.mkdir(parents=True)
        guard=Path("rc-promote/.github/scripts/check_published_v1.py").read_text()
        guard=guard.replace("d86c6b85129c0ee46ca1ab22f1c64ae2e3747690b01f5513302c33f73bfd8f89",hashlib.sha256(wheel.read_bytes()).hexdigest() if file else "0"*64)
        guard=guard.replace("24ca2b3796c21589478384dec97a456ba3ef9d010d7c6d526fff36dc8b19f412",hashlib.sha256(archive.read_bytes()).hexdigest())
        (subpath/"check_published_v1.py").write_text(guard)
        run = step[2]["run"].replace("https://pypi.org/simple",idx.parent.as_uri())
        params={"PACKAGE_VERSION":"1.1.0","DISTRIBUTION":kind,"PATH":os.environ["PATH"],"HOME":str(root)}
        result = subprocess.run([py,"-c",run],cwd=path,env=params,capture_output=True,text=True)
        print(result.stdout)
        if file is not None:
            assert result.returncode==0,result.stderr
            subprocess.run([py,"-c",step[3]["run"]],cwd=path,env=params,check=True)
            subprocess.run([py,"-m","pip","uninstall","-y","aetherx-reprocert"],cwd=path,env=params,check=True)
        else:
            assert result.returncode!=0 and "DO NOT MATCH THE HASHES" in result.stderr,result.stderr
            print("Wrong hash rejected")
    print("PASS synthetic index only, wheel, sdist and tampered hash")
