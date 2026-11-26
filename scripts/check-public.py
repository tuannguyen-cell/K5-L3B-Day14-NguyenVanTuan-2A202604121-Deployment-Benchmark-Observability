"""Check the four CP6 public endpoints without printing the API key."""
import argparse
import json
import os
from pathlib import Path
import urllib.error
import urllib.request
from datetime import datetime, timezone

parser = argparse.ArgumentParser()
parser.add_argument('url')
args = parser.parse_args()
key = os.environ.get('AGENT_API_KEY')
if not key:
    raise SystemExit('Set AGENT_API_KEY in the terminal first; its value will not be printed.')
results = []
for path, authenticated, expected in [('/health', False, 200), ('/ready', False, 200), ('/ask', False, 401), ('/ask', True, 200)]:
    headers = {'Content-Type':'application/json'}
    if authenticated:
        headers['X-API-Key'] = key
    request = urllib.request.Request(args.url.rstrip('/')+path,
        data=json.dumps({'question':'Hello'}).encode() if path == '/ask' else None,
        headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read().decode()
        try:
            payload = json.loads(body)
        except ValueError:
            payload = None
        valid_body = True
        if response.status == expected and expected == 200:
            if path == '/health':
                valid_body = isinstance(payload, dict) and payload.get('status') == 'ok'
            elif path == '/ready':
                valid_body = isinstance(payload, dict) and payload.get('ready') is True
            else:
                valid_body = isinstance(payload, dict) and bool(payload.get('answer'))
        result = {'path':path, 'authenticated':authenticated, 'expected':expected,
                  'status':response.status, 'passed':response.status == expected and valid_body,
                  'body':payload}
        results.append(result)
        print(f'{request.get_method()} {path} auth={authenticated}: HTTP {response.status} (expected {expected})')
destination = Path(__file__).resolve().parents[1]/'reports/public-deployment-check.json'
destination.write_text(json.dumps({'url':args.url,'checked_at_utc':datetime.now(timezone.utc).isoformat(),
                                   'checks':results},indent=2,ensure_ascii=False),encoding='utf-8')
raise SystemExit(0 if all(item['passed'] for item in results) else 1)
