"""앱 동기화 시험용 PC 서버(개발 전용). 앱이 보내는 API 규칙대로 요청을 받아 기록만 한다.

실행: python android/tools/dev_sync_server.py [--port 8765] [--out <폴더>] [--fail-first N]
앱 설정의 서버 주소: 에뮬레이터는 http://10.0.2.2:8765/api/

엔드포인트(docs/team.md의 앱 쪽 제안 규칙)
  PUT  /api/machines/{id}               설비 정보(JSON)
  POST /api/inspections                 점검 결과(JSON, Idempotency-Key 헤더)
  POST /api/inspections/{id}/audio      점검 녹음(multipart, 필드 audio)
  POST /api/repairs                     수리 결과(JSON, Idempotency-Key 헤더)
  POST /api/machines/{id}/enrollment    등록 녹음(multipart, 필드 meta·audio, Idempotency-Key 헤더)
  GET  /api/machines/{id}/model         정상 기준(fg-baseline JSON). <out>/models/{id}.json이 있으면 주고 없으면 204
  GET  /api/machines/{id}/cause-model   원인 분류기(fg-random-forest JSON). <out>/models/{id}_cause.json이 있으면 주고 없으면 204
--fail-first N: 처음 N개 요청에 503을 돌려 앱의 재시도를 시험한다.
"""
import argparse
import json
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARGS = None
SEEN_KEYS = set()
COUNT = {'requests': 0}


def save(kind, name, body, meta=None):
    d = Path(ARGS.out) / kind
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(body)
    log = Path(ARGS.out) / 'log.jsonl'
    with log.open('a', encoding='utf-8') as f:
        f.write(json.dumps(dict(t=time.strftime('%H:%M:%S'), kind=kind, name=name, bytes=len(body), **(meta or {})), ensure_ascii=False) + '\n')


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, body=b'', ctype='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if n else b''

    def _maybe_fail(self):
        COUNT['requests'] += 1
        if COUNT['requests'] <= ARGS.fail_first:
            self._body()
            print(f'503 (시험용 실패 {COUNT["requests"]}/{ARGS.fail_first}) {self.command} {self.path}')
            self._reply(503)
            return True
        return False

    def do_PUT(self):
        if self._maybe_fail():
            return
        m = re.fullmatch(r'/api/machines/([^/]+)', self.path)
        if not m:
            return self._reply(404)
        body = self._body()
        json.loads(body)
        save('machines', f'{m.group(1)}.json', body)
        print('설비', m.group(1))
        self._reply(200, b'{}')

    def do_POST(self):
        if self._maybe_fail():
            return
        body = self._body()
        key = self.headers.get('Idempotency-Key')
        if self.path == '/api/inspections':
            doc = json.loads(body)
            dup = key in SEEN_KEYS
            SEEN_KEYS.add(key)
            if not dup:
                save('inspections', f'{doc["id"]}.json', body, dict(machine=doc['machineId'], t2=round(doc['t2'], 3), ucl=round(doc['ucl'], 3)))
            print('점검 결과', doc['machineId'], 'T2=%.3f UCL=%.3f' % (doc['t2'], doc['ucl']), '(중복 무시)' if dup else '')
            return self._reply(200, b'{}')
        m = re.fullmatch(r'/api/inspections/([^/]+)/audio', self.path)
        if m:
            wav = body[body.find(b'RIFF'):] if b'RIFF' in body else b''
            save('audio', f'{m.group(1)}.wav', wav)
            print('점검 녹음', m.group(1), len(wav), 'B')
            return self._reply(200, b'{}')
        if self.path == '/api/repairs':
            doc = json.loads(body)
            if key not in SEEN_KEYS:
                SEEN_KEYS.add(key)
                save('repairs', f'{doc["id"]}.json', body, dict(machine=doc['machineId'], cause=doc['cause']))
            print('수리 결과', doc['machineId'], doc['cause'])
            return self._reply(200, b'{}')
        m = re.fullmatch(r'/api/machines/([^/]+)/enrollment', self.path)
        if m:
            wav = body[body.find(b'RIFF'):] if b'RIFF' in body else b''
            if key not in SEEN_KEYS:
                SEEN_KEYS.add(key)
                save('enrollment', f'{key}.wav', wav, dict(machine=m.group(1)))
            print('등록 녹음', m.group(1), len(wav), 'B')
            return self._reply(200, b'{}')
        self._reply(404)

    def do_GET(self):
        if self._maybe_fail():
            return
        m = re.fullmatch(r'/api/machines/([^/]+)/(model|cause-model)', self.path)
        if not m:
            return self._reply(404)
        kind = m.group(2)
        f = Path(ARGS.out) / 'models' / (f'{m.group(1)}.json' if kind == 'model' else f'{m.group(1)}_cause.json')
        if f.exists():
            print('기준 파일 전송' if kind == 'model' else '원인 분류기 전송', m.group(1), flush=True)
            return self._reply(200, f.read_bytes())
        self._reply(204)

    def log_message(self, fmt, *args):
        pass


def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--out', default=str(Path.home() / 'fg-tools' / 'dev-server'))
    ap.add_argument('--fail-first', type=int, default=0)
    ARGS = ap.parse_args()
    Path(ARGS.out).mkdir(parents=True, exist_ok=True)
    print(f'시험 서버 http://127.0.0.1:{ARGS.port}/api/ (에뮬레이터에서는 10.0.2.2) · 기록 {ARGS.out}', flush=True)
    # 에뮬레이터의 10.0.2.2는 PC의 127.0.0.1로 연결되므로 외부에는 열지 않는다
    ThreadingHTTPServer(('127.0.0.1', ARGS.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
