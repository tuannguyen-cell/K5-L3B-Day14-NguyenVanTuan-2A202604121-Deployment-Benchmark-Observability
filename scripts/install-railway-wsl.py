"""Install the official Linux Railway CLI into the workspace, without npm."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import urllib.request

runtime = Path(__file__).resolve().parents[2] / '.runtime' / 'day14-linux'
destination = runtime / 'railway'
destination.mkdir(parents=True, exist_ok=True)
request = urllib.request.Request(
    'https://api.github.com/repos/railwayapp/cli/releases/latest',
    headers={'User-Agent': 'day14-lab-setup'},
)
with urllib.request.urlopen(request, timeout=60) as response:
    release = json.load(response)
asset = next(a for a in release['assets']
             if a['name'].endswith('-x86_64-unknown-linux-musl.tar.gz'))
archive = runtime / asset['name']
print(f'Downloading {asset["name"]}', flush=True)
urllib.request.urlretrieve(asset['browser_download_url'], archive)
digest = asset.get('digest')
if digest and digest.startswith('sha256:'):
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if actual != digest.split(':', 1)[1]:
        raise RuntimeError('Railway download checksum mismatch')
with tarfile.open(archive) as package:
    member = next(m for m in package.getmembers()
                  if Path(m.name).name == 'railway' and m.isfile())
    source = package.extractfile(member)
    binary = destination / 'railway'
    binary.write_bytes(source.read())
    binary.chmod(0o755)
subprocess.run([str(binary), '--version'], check=True)
