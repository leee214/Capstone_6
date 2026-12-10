"""화면 시안 그리기(촬영 전 디자인 확인용). 카메라 자리는 회색 그림, 휴대폰 자리는 실제 앱 화면 캡처를 쓴다.
판정 값은 2026-11-24 시험(재생 파일 02·03·10·04·05)의 실제 앱 결과다(docs/RERECORD_TEST.md 1.3절).
사용: python preview.py <출력 폴더> <결과 화면 캡처 폴더(result_NN.png)> <녹음 중 화면 캡처.png>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import render as R
from meta import META

ITEMS = [dict(truth='정상', verdict='정상', ratio=0.26, cause=None, prob=None, src='02'),
         dict(truth='역지 밸브', verdict='이상', ratio=5.9, cause='역지 밸브', prob=0.95, src='03'),
         dict(truth='정상', verdict='정상', ratio=0.27, cause=None, prob=None, src='10'),
         dict(truth='역지 밸브', verdict='이상', ratio=6.0, cause='역지 밸브', prob=0.99, src='04'),
         dict(truth='토출 밸브', verdict='이상', ratio=3.2, cause='토출 밸브', prob=0.86, src='05')]


def sample_events():
    t = 6.0
    for it in ITEMS:
        it.update(t_play=t, t_rec=t + 1.1, t_result=t + 1.1 + 12 + 2.5,
                  verdict_ok=(it['verdict'] == '이상') == (it['truth'] != '정상'),
                  source_short=f"시험 구간 재생 파일 {it['src']} (실제 상태는 판정 뒤 공개)")
        t = it['t_result'] + 6
    return dict(items=ITEMS)


def cam_placeholder():
    cx, cy, cw, ch = R.CAM
    im = Image.new('RGB', (cw, ch))
    d = ImageDraw.Draw(im)
    for y in range(ch):
        v = int(30 * y / ch)
        d.line((0, y, cw, y), fill=(48 + v, 54 + v, 62 + v))
    d.rounded_rectangle((cw * 0.18, ch * 0.30, cw * 0.42, ch * 0.86), radius=16, fill=(30, 32, 36))
    d.ellipse((cw * 0.23, ch * 0.55, cw * 0.37, ch * 0.80), fill=(60, 62, 68))
    d.ellipse((cw * 0.27, ch * 0.37, cw * 0.33, ch * 0.47), fill=(60, 62, 68))
    d.rounded_rectangle((cw * 0.58, ch * 0.52, cw * 0.86, ch * 0.66), radius=14, fill=(20, 22, 26))
    R.text(d, (cw / 2, ch * 0.12), '갤럭시 탭 카메라 영상이 들어갈 자리', 28, 700, (230, 233, 237), 'mm')
    return im


def frame(t, ev, chrome, shot):
    base = Image.new('RGB', (R.W, R.H), R.BG)
    base.paste(cam_placeholder(), (R.CAM[0], R.CAM[1]))
    base.paste(Image.open(shot).convert('RGB').resize((R.PHONE[2], R.PHONE[3]), Image.LANCZOS), (R.PHONE[0], R.PHONE[1]))
    base = base.convert('RGBA')
    base.alpha_composite(chrome)
    base.alpha_composite(R.live(t, ev, META))
    return base.convert('RGB')


def main():
    out, shots, rec_shot = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    out.mkdir(parents=True, exist_ok=True)
    ev = sample_events()
    chrome = R.chrome(META)
    it = ev['items']
    R.title_card(META).save(out / '0_title.png')
    frame(it[1]['t_rec'] + 5.2, ev, chrome, rec_shot).save(out / '1_recording.png')
    frame(it[1]['t_result'] + 1, ev, chrome, shots / 'result_03.png').save(out / '2_result_fault.png')
    frame(it[4]['t_result'] + 1, ev, chrome, shots / 'result_05.png').save(out / '3_last_result.png')
    R.end_card(ev, META).save(out / '4_end.png')
    print('시안:', out)


if __name__ == '__main__':
    main()
