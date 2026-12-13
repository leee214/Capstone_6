"""시연 촬영: 탭 카메라·노트북 마이크 녹화 + 휴대폰 화면 녹화 + 시연 파일 자동 점검 + 시각 기록.

전제: 휴대폰 USB 연결(adb), 앱이 시연 설비 상세 화면, 갤럭시 S24+(1080×2340) 화면 좌표.
각 점검: 점검 시작 → 위치 맞추기 → 조건·확인 3개 → 재생 1초 뒤 녹음 → 결과 화면 감지 → 3초 보여 줌 → 뒤로.
결과 값(이상 정도·원인·확률)은 앱 화면 글자에서 그대로 읽는다. 실제 상태는 재생 파일 정답표에서 온다.
출력 폴더: camera.mp4, phone_N.mp4, events.json → compose.py로 합친다.
사용: python record.py <출력 폴더> [--machine Demo2] [--camera "..."] [--mic "..."]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import wave
import winsound
from pathlib import Path

os.environ['MSYS_NO_PATHCONV'] = '1'
PKG = 'com.factoryguardian.sound.resnet18.integration'  # 디버그 빌드 앱 ID(android/README.md)
LIVE = Path.home() / 'fg-data' / 'sound' / 'demo_live' / '3_시연'
# 시연 파일(정답표 순서로 미리 고정, docs/DEMO_LIVE.md 5절)
TESTS = [('1_정상.wav', '정상', '02'), ('2_역지밸브.wav', '역지 밸브', '03'), ('3_정상.wav', '정상', '10'),
         ('4_역지밸브.wav', '역지 밸브', '04'), ('5_토출밸브.wav', '토출 밸브', '05')]
XY = dict(start=(786, 2109), align=(538, 2109), chip=(195, 1679), checks=[(92, 1803), (92, 1904), (92, 2004)],
          record=(538, 2113), back=(78, 164))


class Phone:
    def __init__(self, dev):
        self.dev = dev

    def adb(self, *a, **kw):
        return subprocess.run(['adb', '-s', self.dev, *a], capture_output=True, **kw)

    def tap(self, xy, wait=0.6):
        self.adb('shell', 'input', 'tap', str(xy[0]), str(xy[1]))
        time.sleep(wait)

    def texts(self):
        self.adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
        x = self.adb('exec-out', 'cat', '/sdcard/ui.xml').stdout.decode('utf-8', 'replace')
        return x, re.findall(r'text="([^"]+)"', x)


def owner_node(xml, text):
    ns = re.findall(r'<node[^>]*>', xml)
    i = next((k for k, n in enumerate(ns) if f'text="{text}"' in n), None)
    return '' if i is None else next((ns[k] for k in range(i, -1, -1) if 'clickable="true"' in ns[k]), '')


def camera_start(out, cam, mic):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-f', 'dshow', '-rtbufsize', '702M', '-video_size', '1280x720', '-framerate', '30',
           '-i', f'video={cam}:audio={mic}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
           '-c:a', 'aac', '-b:a', '160k', '-progress', 'pipe:1', '-nostats', str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    t0 = {}

    def watch():
        for line in p.stdout:
            if line.startswith('out_time_us=') and 't' not in t0:
                us = int(line.split('=')[1]) if line.split('=')[1].strip().lstrip('-').isdigit() else 0
                if us > 0:
                    t0['t'] = time.time() - us / 1e6
    threading.Thread(target=watch, daemon=True).start()
    for _ in range(100):
        if 't' in t0:
            return p, t0['t']
        time.sleep(0.1)
    p.kill()
    sys.exit('카메라 녹화가 시작되지 않음(장치 이름·탭 연결 확인)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--device', default='R3CX30D24HY')
    ap.add_argument('--machine', default='Demo2')
    ap.add_argument('--camera', default='관우의 Tab S9 FE (Windows 가상 카메라)')
    ap.add_argument('--mic', default='마이크 배열(디지털 마이크용 인텔® 스마트 사운드 기술)')
    ap.add_argument('--hold', type=float, default=3.0, help='결과 화면을 보여 주는 초')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ph = Phone(a.device)
    xml, tx = ph.texts()
    if '점검 시작' not in tx or a.machine not in tx:
        sys.exit(f'휴대폰이 {a.machine} 설비 상세 화면이 아님')
    if a.camera.lower() == 'none':  # 탭 카메라 앱으로 따로 녹화(나중에 소리로 시간 맞춤)
        cam_proc, t_cam = None, time.time()
        print('카메라는 따로 녹화(탭). 시각만 기록', flush=True)
    else:
        cam_proc, t_cam = camera_start(out / 'camera.mp4', a.camera, a.mic)
        print('카메라 녹화 시작', flush=True)
    time.sleep(3)
    ev = dict(t_cam=t_cam, machine=a.machine, items=[], phone_segments=[])
    try:
        for i, (fname, truth, src) in enumerate(TESTS, 1):
            seg = f'/sdcard/fg_seg{i}.mp4'
            rec = subprocess.Popen(['adb', '-s', a.device, 'shell', 'screenrecord', '--bit-rate', '8000000',
                                    '--time-limit', '120', seg])
            t_seg = time.time() - 0.4  # 실측 보정(2026-11-24 take2: 카메라 속 휴대폰과 화면 녹화 카운트다운 비교)
            time.sleep(1.0)
            ph.tap(XY['start'], 2.5)
            ph.tap(XY['align'], 3.0)
            ph.tap(XY['chip'])
            for c in XY['checks']:
                ph.tap(c, 0.4)
            xml, tx = ph.texts()
            btn = owner_node(xml, '위치 확인 없이 녹음 · 10초') or owner_node(xml, '녹음 시작 · 10초')
            if 'enabled="true"' not in btn:
                raise RuntimeError(f'{fname}: 위치 맞추기 화면이 준비되지 않음')
            wav = str(LIVE / fname)
            with wave.open(wav) as h:
                dur = h.getnframes() / h.getframerate()
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
            t_play = time.time()
            time.sleep(1.0)
            ph.tap(XY['record'], 0)
            t_rec = time.time()
            time.sleep(max(0.0, dur - (time.time() - t_play)) + 0.3)
            winsound.PlaySound(None, 0)
            item = dict(file=fname, truth=truth, source_short=f'시험 구간 재생 파일 {src} (실제 상태는 판정 뒤 공개)',
                        t_play=t_play, t_rec=t_rec)
            for _ in range(30):
                xml, tx = ph.texts()
                ratio = re.findall(r'^([0-9.]+)배$', '\n'.join(tx), re.M)
                if '점검 결과' in tx and ratio:
                    item['t_result'] = time.time()
                    item['ratio'] = float(ratio[0])
                    item['verdict'] = '이상' if item['ratio'] > 1 else '정상'
                    k = tx.index('원인 후보') if '원인 후보' in tx else None
                    name, pr = (tx[k + 1], tx[k + 2]) if k is not None else ('없음', '-')
                    m = re.search(r'([0-9]+)%', pr)
                    item['cause'] = name if m else None
                    item['prob'] = int(m.group(1)) / 100 if m else None
                    break
                if '다시 녹음해 주세요' in tx:
                    item.update(t_result=time.time(), ratio=0.0, verdict='판정 안 함', cause=None, prob=None)
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError(f'{fname}: 결과 화면을 찾지 못함')
            item['verdict_ok'] = (item['verdict'] == '이상') == (truth != '정상') and item['verdict'] != '판정 안 함'
            ev['items'].append(item)
            print(f"{i}. {fname}: {item['verdict']} {item['ratio']}배 {item['cause'] or ''} {item['prob'] or ''}", flush=True)
            time.sleep(a.hold)
            ph.tap(XY['back'], 2.0)
            if '점검 시작' not in ph.texts()[1]:
                ph.adb('shell', 'input', 'keyevent', '4')
                time.sleep(2.0)
            ph.adb('shell', 'pkill', '-2', 'screenrecord')
            rec.wait(timeout=15)
            time.sleep(0.8)
            local = out / f'phone_{i}.mp4'
            ph.adb('pull', seg, str(local))
            ph.adb('shell', 'rm', seg)
            ev['phone_segments'].append(dict(file=local.name, t_start=t_seg))
            xml, tx = ph.texts()
            if '점검 시작' not in tx:
                raise RuntimeError('설비 상세 화면으로 돌아오지 않음')
    finally:
        time.sleep(2)
        ev['t_end'] = time.time()
        try:
            if cam_proc is None:
                raise StopIteration
            cam_proc.stdin.write('q')
            cam_proc.stdin.flush()
            cam_proc.wait(timeout=20)
        except StopIteration:
            pass
        except Exception:
            cam_proc.kill()
        (out / 'events.json').write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding='utf-8')
    ok = sum(it['verdict_ok'] for it in ev['items'])
    print(f'촬영 끝: {ok}/{len(ev["items"])} 일치 → python compose.py "{out}"')


if __name__ == '__main__':
    main()
