"""Check a copied Windows bundle without bypassing its public-destination policy.

Analysis success, rendered DOM and review workflows are covered separately by
the source browser suites. This verifies packaging, UI and security boundaries.
"""

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright
from browser_jobs import ui_job_result


class PrivateEndpoint(BaseHTTPRequestHandler):
    requests_received = 0

    def do_GET(self):
        type(self).requests_received += 1
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'Private endpoint must not be fetched')

    def log_message(self, *args):
        pass


def request_json(address, payload=None, headers=None):
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    request = Request(address, data=data, headers={'Content-Type': 'application/json', **(headers or {})})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def expect_error(address, status, payload=None, headers=None):
    try:
        request_json(address, payload, headers)
    except HTTPError as error:
        assert error.code == status, (error.code, error.read())
    else:
        raise AssertionError(f'Expected HTTP {status}')


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--report', type=Path, help='Optional new report file; never overwrite')
    args = parser.parse_args()
    original = args.bundle.resolve()
    if args.report and args.report.exists():
        parser.error('Report already exists')
    manifest_raw = (original / 'build-manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    for name, expected in manifest['bundle_sha256'].items():
        path = (original / name).resolve()
        assert path.is_relative_to(original), 'Invalid manifest path'
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, name
    fixture = ThreadingHTTPServer(('127.0.0.1', 0), PrivateEndpoint)
    PrivateEndpoint.requests_received = 0
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    private_url = f'http://127.0.0.1:{fixture.server_port}/private'
    try:
        with tempfile.TemporaryDirectory(prefix='yeardream-packaged-') as tmp:
            directory = Path(tmp)
            bundle = directory / '한글 배포 폴더' / 'YearDream'
            shutil.copytree(original, bundle)
            working = directory / 'unrelated working directory'
            working.mkdir()
            # Existing user output must survive every rejected/failed analysis.
            before = {name: b'{"synthetic_previous_result": true}\n'
                      for name in ('result.json', 'result_extra.json')}
            for name, raw in before.items():
                (bundle / name).write_bytes(raw)
            environment = os.environ.copy()
            environment['LOCALAPPDATA'] = str(directory / 'local-app-data')
            for key in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV'):
                environment.pop(key, None)
            environment['PATH'] = str(Path(os.environ['SystemRoot']) / 'System32')
            with socket.socket() as reserved:
                reserved.bind(('127.0.0.1', 0))
                reserved.listen()
                collision = subprocess.run(
                    [str(bundle / 'YearDream.exe'), '--no-browser', '--port', str(reserved.getsockname()[1])],
                    cwd=working, env=environment, capture_output=True, timeout=30,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                assert collision.returncode == 1 and b'Cannot start YearDream' in collision.stdout
            with tempfile.TemporaryFile() as log:
                process = subprocess.Popen(
                    [str(bundle / 'YearDream.exe'), '--no-browser', '--port', '0'],
                    cwd=working, env=environment, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                try:
                    deadline = time.monotonic() + 30
                    base = None
                    while time.monotonic() < deadline:
                        log.seek(0)
                        output = log.read().decode('utf-8', errors='replace')
                        for line in output.splitlines():
                            if line.startswith('YearDream: '):
                                base = line.removeprefix('YearDream: ').strip()
                        if base:
                            try:
                                assert request_json(base + '/api/health') == {'status': 'ok'}
                                break
                            except (URLError, TimeoutError):
                                pass
                        if process.poll() is not None:
                            raise RuntimeError(output)
                        time.sleep(0.1)
                    else:
                        raise RuntimeError('Packaged server did not start:\n' + output)
                    assert '/api/analyze' in request_json(base + '/openapi.json')['paths']
                    expect_error(base + '/api/health', 400, headers={'Host': 'untrusted.example'})
                    expect_error(base + '/api/history', 403, headers={'Origin': 'https://untrusted.example'})
                    expect_error(base + '/api/analyze', 422, {'url': private_url, 'collection_mode': 'invalid'})
                    expect_error(base + '/api/analyze', 502, {'url': private_url})
                    with sync_playwright() as playwright:
                        browser = playwright.chromium.launch(channel='msedge', headless=True)
                        try:
                            page = browser.new_page()
                            page_errors = []
                            page.on('pageerror', lambda error: page_errors.append(str(error)))
                            response = page.goto(base)
                            assert response.headers['x-frame-options'] == 'DENY'
                            assert page.locator('#download').is_disabled()
                            # Dynamic mode must still import/launch bundled Playwright,
                            # then reject private targets before making a request.
                            page.locator('#url').fill(private_url)
                            page.locator('#collectionMode').select_option('browser')
                            with page.expect_response('**/api/jobs', timeout=30000) as created:
                                page.locator('#analyze').click()
                            status, failure = ui_job_result(page, created.value)
                            assert status == 502, failure
                            assert page.locator('#analyze').is_enabled()
                            assert page.locator('#download').is_disabled()
                            page.goto(base + '/history')
                            assert page.request.get(base + '/api/history').status == 200
                            assert page_errors == [], page_errors
                        finally:
                            browser.close()
                    assert PrivateEndpoint.requests_received == 0
                    assert before == {name: (bundle / name).read_bytes() for name in before}
                    assert (directory / 'local-app-data' / 'YearDream' / 'history.sqlite3').is_file()
                    assert not (bundle / 'history.sqlite3').exists()
                    assert not any((working / name).exists() for name in before)
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
    finally:
        fixture.shutdown()
        fixture.server_close()
    report = {
        'status': 'passed',
        'scope': 'Build-PC startup, UI and security boundaries; analysis success is tested separately in source suites',
        'executable_sha256': manifest['bundle_sha256']['YearDream.exe'],
        'manifest_sha256': hashlib.sha256(manifest_raw).hexdigest(),
        'checks': ['bundle hashes', 'Korean/spaced path', 'unrelated cwd', 'Python removed from PATH',
                   'health/UI/OpenAPI', 'port collision', 'Host/Origin rejection', 'private URL rejection',
                   'packaged Edge launch and private URL rejection', 'zero private endpoint requests',
                   'failed analysis preserves existing output', 'isolated SQLite location'],
        'not_covered': ['successful packaged analysis', 'other-PC execution', 'real-site detection accuracy'],
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps(report))


if __name__ == '__main__':
    run()
