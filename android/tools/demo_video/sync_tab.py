"""탭 카메라 앱으로 따로 찍은 영상을 촬영 기록(events.json)에 소리로 맞춰 camera.mp4로 잘라 낸다.

방법: 탭 영상 소리에서 시연 재생 파일(재생 시작 시각을 아는 소리)이 나오는 위치를 상호상관으로 찾는다.
파일마다 '탭 영상 시각 − 재생 시작(벽시계)' 차이를 구하고 중앙값으로 맞춘다. 파일 간 차이(어긋남)도 출력한다.
사용: python sync_tab.py <촬영 폴더> <탭 영상 파일>
출력: <촬영 폴더>/camera.mp4(t_cam부터 t_end까지, 탭 소리 포함), sync.json
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt

FS = 8000
LIVE = Path.home() / 'fg-data' / 'sound' / 'demo_live' / '3_시연'


def load_audio(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(FS), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<i2').astype(np.float64) / 32768


def band(x):
    sos = butter(4, [200, 3500], btype='band', fs=FS, output='sos')
    y = sosfiltfilt(sos, x)
    return (y - y.mean()) / (y.std() + 1e-12)


def read_wav(p):
    with wave.open(str(p)) as h:
        x = np.frombuffer(h.readframes(h.getnframes()), '<i2').astype(np.float64) / 32768
        rate = h.getframerate()
    from scipy.signal import resample_poly
    return resample_poly(x, FS, rate) if rate != FS else x


def main():
    folder, tab = Path(sys.argv[1]), Path(sys.argv[2])
    ev = json.loads((folder / 'events.json').read_text(encoding='utf-8'))
    a = band(load_audio(tab))
    offs = []
    for it in ev['items']:
        ref = band(read_wav(LIVE / it['file']))[: 8 * FS]  # 앞 8초
        c = fftconvolve(a, ref[::-1], mode='valid')
        e = np.sqrt(np.maximum(fftconvolve(a ** 2, np.ones(len(ref)), mode='valid'), 0)) + 1e-9
        ncc = c / (e * np.linalg.norm(ref))
        k = int(np.argmax(ncc))
        offs.append(dict(file=it['file'], tab_time=k / FS, ncc=round(float(ncc[k]), 3), offset=k / FS - it['t_play']))
    o = np.array([x['offset'] for x in offs])
    off = float(np.median(o))
    start = ev['t_cam'] + off
    dur = ev['t_end'] - ev['t_cam']
    info = dict(offset=off, spread=float(o.max() - o.min()), start_in_tab=start, matches=offs)
    (folder / 'sync.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    for x in offs:
        print(f"{x['file']}: 탭 {x['tab_time']:.2f}초, 상관 {x['ncc']}, 차이 {x['offset'] - off:+.3f}초")
    if start < 0:
        sys.exit(f'탭 영상이 촬영 기록보다 늦게 시작함({start:.1f}초)')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{start:.3f}', '-i', str(tab), '-t', f'{dur:.3f}',
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-ar', '48000',
                    str(folder / 'camera.mp4')], check=True)
    print(f'camera.mp4: 탭 영상 {start:.2f}초부터 {dur:.1f}초 (파일 간 어긋남 {info["spread"] * 1000:.0f} ms)')


if __name__ == '__main__':
    main()
