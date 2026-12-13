"""시연용 재생 도구(Windows). 노트북에서 WAV를 재생하고 약 1초 뒤 휴대폰 앱 녹음 버튼을 누른다.

두 가지 방식
 - 자동(--tap X Y): adb로 녹음 버튼을 누르고, 녹음이 끝난 뒤 앱 녹음 파일 수가 1 늘었는지 확인한다.
   늘지 않으면 바로 멈춘다(소리만 나고 녹음되지 않는 일을 막는다). 디버그 빌드에서만 확인 가능(run-as).
 - 수동(--tap 생략): 재생 1초 뒤 '지금 녹음' 안내를 띄우면 사람이 누른다. 파일마다 Enter로 넘어간다.

사용 예(갤럭시 S24+ 1080×2340, 새 설비 등록의 정상 녹음 화면 버튼 위치):
  python android/tools/demo_play.py --tap 538 1063 --count enroll <FG_DATA_SOUND>/demo_live/1_등록/E*.wav
  python android/tools/demo_play.py <FG_DATA_SOUND>/demo_live/3_시연/*.wav      (수동)
다른 기종은 버튼 위치를 다시 잰다(adb shell getevent 또는 화면 캡처).
"""
import argparse
import glob
import os
import subprocess
import sys
import time
import wave
import winsound
from pathlib import Path

PKG = 'com.factoryguardian.sound.resnet18.integration'  # 디버그 빌드 앱 ID(android/README.md)
os.environ['MSYS_NO_PATHCONV'] = '1'


def adb(dev, *a):
    cmd = ['adb'] + (['-s', dev] if dev else []) + list(a)
    return subprocess.run(cmd, capture_output=True)


def n_files(dev, folder):
    r = adb(dev, 'shell', 'run-as', PKG, 'ls', f'files/{folder}')
    if r.returncode:
        sys.exit(f'앱 폴더 files/{folder}를 읽지 못함: {r.stderr.decode(errors="replace").strip()}')
    return len(r.stdout.split())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('wavs', nargs='+')
    ap.add_argument('--tap', nargs=2, type=int, metavar=('X', 'Y'), help='녹음 버튼 좌표(생략하면 수동)')
    ap.add_argument('--count', choices=['enroll', 'recordings'], default='enroll',
                    help='녹음 확인에 쓸 앱 폴더: 등록 녹음 enroll, 점검 녹음 recordings')
    ap.add_argument('--device', help='adb 기기 번호(여러 대 연결 시)')
    ap.add_argument('--lead', type=float, default=1.0, help='재생 시작부터 녹음까지 초')
    ap.add_argument('--gap', type=float, default=4.0, help='재생이 끝난 뒤 다음 파일까지 초(분석·저장 시간)')
    a = ap.parse_args()
    files = [f for p in a.wavs for f in sorted(glob.glob(p))]
    if not files:
        sys.exit('재생할 파일이 없음')
    for i, f in enumerate(files, 1):
        with wave.open(f) as h:
            dur = h.getnframes() / h.getframerate()
        if dur < a.lead + 12.5:
            sys.exit(f'{f}: {dur:.1f}초. 녹음(예비 2초 + 10초)보다 짧다')
        if not a.tap:
            input(f'[{i}/{len(files)}] {Path(f).name} 준비되면 Enter (재생 {a.lead:.0f}초 뒤 녹음을 누르세요)')
        n0 = n_files(a.device, a.count) if a.tap else None
        winsound.PlaySound(f, winsound.SND_FILENAME | winsound.SND_ASYNC)
        t0 = time.time()
        time.sleep(a.lead)
        if a.tap:
            adb(a.device, 'shell', 'input', 'tap', str(a.tap[0]), str(a.tap[1]))
        else:
            print('  >>> 지금 녹음 <<<', flush=True)
        time.sleep(max(0.0, dur - (time.time() - t0)) + 0.3)
        winsound.PlaySound(None, 0)
        if a.tap:
            time.sleep(a.gap)
            n1 = n_files(a.device, a.count)
            print(f'[{i}/{len(files)}] {Path(f).name}: 앱 녹음 {n0}→{n1}', flush=True)
            if n1 != n0 + 1:
                sys.exit('녹음이 저장되지 않았다(품질 불합격이거나 화면이 다름). 폰 화면을 확인한 뒤 이 파일부터 다시 실행한다.')
    print('끝')


if __name__ == '__main__':
    main()
