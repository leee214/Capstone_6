"""촬영 폴더(record.py 출력)를 1920×1080 시연 영상으로 합친다.

입력 폴더: camera.mp4(탭 카메라 + 노트북 마이크), phone_N.mp4(휴대폰 화면 녹화 구간), events.json(벽시계 시각)
출력: <폴더>/demo_video.mp4 = 시작 화면 5초 + 본편 + 결과 화면 8초
사용: python compose.py <촬영 폴더>
"""
import json
import subprocess
import sys
from pathlib import Path

import render as R
from meta import META

FPS_LIVE = 10
# 탭 가상 카메라는 1280×720 안에 세로 화면(506×720, x 387부터)을 보낸다. 가로 화면이면 빈 문자열로 둔다.
CAM_CROP = 'crop=506:720:387:0,' if R.PORTRAIT else ''


def probe_duration(p):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


MASK_FROM_SEG = 3.6   # 화면 녹화 구간 시작 뒤 '위치 맞추기'(카메라 미리보기)가 뜨기 시작하는 시점(초, 실측 4.0)
MASK_AFTER_REC = 0.5  # 녹음 버튼 뒤 미리보기가 사라지기까지 여유
MASK_H = 0.58         # 미리보기가 보이는 휴대폰 화면 위쪽 비율(아래는 앱 설정 시트)
FF_SPEED = 4          # 이동 구간 빨리 감기 배속
FF_AFTER_RESULT = 4.0  # 판정 감지 뒤 결과를 실제 속도로 보여 주는 초
FF_BEFORE_PLAY = 2.0   # 다음 재생 몇 초 전부터 실제 속도


def rel_events(ev):
    """벽시계 → 카메라 시작 기준 초. 가림 구간(mask)과 빨리 감기 구간(ff)도 계산한다."""
    t0 = ev['t_cam']
    dur = ev['t_end'] - t0
    items = []
    for it in ev['items']:
        it = dict(it)
        for k in ('t_play', 't_rec', 't_result'):
            it[k] = it[k] - t0
        items.append(it)
    mask = [(s['t_start'] - t0 + MASK_FROM_SEG, it['t_rec'] + MASK_AFTER_REC)
            for s, it in zip(ev['phone_segments'], items)]
    ff, prev = [], 0.5
    for it in items:
        a, b = prev, it['t_play'] - FF_BEFORE_PLAY
        if b - a > 2:
            ff.append((a, b))
        prev = it['t_result'] + FF_AFTER_RESULT
    if dur - 0.5 - prev > 2:
        ff.append((prev, dur - 0.5))
    return dict(items=items, mask=mask, ff=ff, ff_speed=FF_SPEED), t0


def still_clip(img, seconds, path):
    png = path.with_suffix('.png')
    img.save(png)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-framerate', '30', '-t', str(seconds), '-i', str(png),
                    '-f', 'lavfi', '-t', str(seconds), '-i', 'anullsrc=r=48000:cl=stereo',
                    '-vf', 'format=yuv420p,fade=t=in:st=0:d=0.5,fade=t=out:st=%g:d=0.5' % (seconds - 0.5),
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-shortest', str(path)], check=True)


def main_clip(folder, ev_rel, t0, ev):
    cam = folder / 'camera.mp4'
    dur = ev['t_end'] - t0
    chrome_png = folder / '_chrome.png'
    R.chrome(META).save(chrome_png)
    segs = ev['phone_segments']
    inputs = ['-i', str(cam), '-loop', '1', '-i', str(chrome_png)]
    for s in segs:
        inputs += ['-i', str(folder / s['file'])]
    live_idx = 2 + len(segs)
    inputs += ['-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{R.W}x{R.H}', '-r', str(FPS_LIVE), '-i', 'pipe:0']
    cx, cy, cw, ch = R.CAM
    px, py, pw, ph = R.PHONE
    f = [f'color=c=0x{R.BG[0]:02x}{R.BG[1]:02x}{R.BG[2]:02x}:s={R.W}x{R.H}:r=30:d={dur:.3f}[bg]',
         f'[0:v]setpts=PTS-STARTPTS,fps=30,{CAM_CROP}scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch}[cam]']
    # 휴대폰 구간: 각 구간을 다음 구간 시작까지 마지막 장면으로 늘려 이어 붙인다. 첫 구간 앞은 첫 장면으로 채운다.
    labels = []
    for i, s in enumerate(segs):
        st = s['t_start'] - t0
        d = probe_duration(folder / s['file'])
        nxt = (segs[i + 1]['t_start'] - t0) if i + 1 < len(segs) else dur
        pad_end = max(0.0, nxt - (st + d))
        pad_start = max(0.0, st) if i == 0 else 0.0
        trim = max(0.0, -st) if i == 0 else 0.0
        f.append(f'[{2 + i}:v]setpts=PTS-STARTPTS,fps=30,scale={pw}:{ph},setsar=1,trim=start={trim:.3f},setpts=PTS-STARTPTS,'
                 f'tpad=start_mode=clone:start_duration={pad_start:.3f}:stop_mode=clone:stop_duration={pad_end:.3f}[p{i}]')
        labels.append(f'[p{i}]')
    f.append(''.join(labels) + f'concat=n={len(segs)}:v=1:a=0,trim=duration={dur:.3f}[phone0]')
    mh = int(ph * MASK_H) // 2 * 2
    en = '+'.join(f'between(t,{a:.3f},{b:.3f})' for a, b in ev_rel['mask'])
    cover = folder / 'guide_cover.png'  # 시연 입력(demoCamera=spot)으로 캡처한 '녹음 위치 맞추기' 화면(방 대신 등록 사진)
    if cover.exists():
        cover_idx = live_idx + 1
        f.append(f'[{cover_idx}:v]scale={pw}:{ph},crop={pw}:{mh}:0:0,format=rgba[cov]')
        f.append(f"[phone0][cov]overlay=0:0:enable='{en}'[phone]")
    else:
        f.append(f'[phone0]split[pa][pb];[pb]crop={pw}:{mh}:0:0,boxblur=luma_radius=40:luma_power=4:chroma_radius=20:chroma_power=4[pbl];'
                 f"[pa][pbl]overlay=0:0:enable='{en}'[phone]")
    f.append(f'[{live_idx}:v]fps=30,format=rgba[live]')
    f.append(f'[bg][cam]overlay={cx}:{cy}:shortest=0[a]')
    f.append(f'[a][phone]overlay={px}:{py}:eof_action=repeat[b]')
    f.append('[b][1:v]overlay=0:0:shortest=1[c]')
    f.append('[c][live]overlay=0:0:eof_action=repeat,format=yuv420p[v]')
    if (folder / 'guide_cover.png').exists():
        inputs += ['-loop', '1', '-i', str(folder / 'guide_cover.png')]
    out = folder / '_main.mp4'
    cmd = ['ffmpeg', '-y', '-v', 'error'] + inputs + [
        '-filter_complex', ';'.join(f), '-map', '[v]', '-map', '0:a?', '-t', f'{dur:.3f}',
        '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-ar', '48000', '-ac', '2', str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(dur * FPS_LIVE) + 1
    for k in range(n):
        p.stdin.write(R.live(k / FPS_LIVE, ev_rel, META).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit('본편 합성 실패')
    return speed_up(out, ev_rel, dur)


def speed_up(src, ev_rel, dur):
    """이동 구간(ff)만 FF_SPEED배로 빠르게. 재생·녹음·판정 구간은 실제 속도."""
    cuts, t = [], 0.0
    for a, b in ev_rel['ff']:
        if a > t:
            cuts.append((t, a, 1))
        cuts.append((a, b, FF_SPEED))
        t = b
    if dur > t:
        cuts.append((t, dur, 1))
    f, labels = [], ''
    tempo = ','.join(['atempo=2.0'] * {1: 0, 2: 1, 4: 2, 8: 3}[FF_SPEED])
    for i, (a, b, k) in enumerate(cuts):
        f.append(f'[0:v]trim=start={a:.3f}:end={b:.3f},setpts=(PTS-STARTPTS)/{k}[v{i}]')
        at = f',{tempo},volume=0.4' if k > 1 else ''
        f.append(f'[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS{at}[a{i}]')
        labels += f'[v{i}][a{i}]'
    f.append(f'{labels}concat=n={len(cuts)}:v=1:a=1[v][a]')
    out = src.with_name('_main_ff.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-filter_complex', ';'.join(f), '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-ar', '48000', '-ac', '2', str(out)], check=True)
    return out


def main():
    folder = Path(sys.argv[1])
    ev = json.loads((folder / 'events.json').read_text(encoding='utf-8'))
    ev_rel, t0 = rel_events(ev)
    main_mp4 = main_clip(folder, ev_rel, t0, ev)
    title = folder / '_title.mp4'
    end = folder / '_end.mp4'
    still_clip(R.title_card(META), 5, title)
    still_clip(R.end_card(ev_rel, META), 8, end)
    lst = folder / '_list.txt'
    lst.write_text(''.join(f"file '{p.name}'\n" for p in (title, main_mp4, end)), encoding='utf-8')
    out = folder / 'demo_video.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst),
                    '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-ar', '48000', '-ac', '2',
                    '-movflags', '+faststart', str(out)], check=True, cwd=folder)
    print('완성:', out, f'{probe_duration(out):.1f}초')


if __name__ == '__main__':
    main()
