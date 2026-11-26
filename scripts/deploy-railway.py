"""Upload Part 6 from a native Linux context to avoid WSL/NTFS build-context issues.

Activate scripts/activate-wsl.sh, then run this script from Ubuntu.
The target service must already have its root directory set to /06-lab-complete.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--project', required=True)
parser.add_argument('--service', required=True)
parser.add_argument('--environment', default='production')
args = parser.parse_args()
cli = shutil.which('railway')
if not cli:
    raise SystemExit('Activate scripts/activate-wsl.sh first.')
root = Path(__file__).resolve().parents[1]
source = root/'06-lab-complete'
files = [source/'Dockerfile', source/'requirements.txt', source/'.dockerignore']
files += list((source/'app').glob('*.py')) + list((source/'utils').glob('*.py'))
with tempfile.TemporaryDirectory(prefix='day14-railway-', dir='/tmp') as folder:
    stage = Path(folder)
    manifest = {}
    for path in files:
        relative = path.relative_to(source)
        destination = stage/'06-lab-complete'/relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes().replace(b'\r\n', b'\n')
        destination.write_bytes(data)
        manifest[str(relative)] = hashlib.sha256(data).hexdigest()
    (stage/'.dockerignore').write_text('.env\n.env.*\n__pycache__/\n*.pyc\n.git/\n')
    (root/'reports/railway-deploy-source-manifest.json').write_text(json.dumps({
        'source':'06-lab-complete',
        'transport':'native Linux staging; source content unchanged except CRLF normalization',
        'files':manifest}, indent=2))
    subprocess.run([cli, 'up', '--detach', '--project', args.project, '--environment',
                    args.environment, '--service', args.service, '--json'], cwd=stage, check=True)
