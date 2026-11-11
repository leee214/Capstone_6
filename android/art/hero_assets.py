"""결과 화면용 공기압축기 렌더(art/render/hero)를 앱 리소스로 바꾼다.

입력: blender --background --python art/blender/machines.py -- compressor art/render/hero --hero
출력
 - app/src/main/res/drawable-nodpi/hero_compressor.webp      기계 렌더(투명 배경, 6:5로 자름)
 - app/src/main/res/drawable-nodpi/hero_mask_<부위>.webp     고장 부위 마스크(흰색 + 투명도)
 - app/src/main/res/drawable-nodpi/part_<부위>.webp          원인 목록용 부위 확대(밝은 배경, 부위 붉게 칠함)
 - app/src/main/assets/hero/compressor.json                  자른 이미지 기준 부위 표시 지점(0~1)
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

ART = Path(__file__).resolve().parent
SRC = ART / 'render' / 'hero'
RES = ART.parent / 'app/src/main/res/drawable-nodpi'
ASSETS = ART.parent / 'app/src/main/assets/hero'
PARTS = ['LIV', 'LOV', 'NRV', 'Piston', 'Flywheel', 'Riderbelt', 'Bearing']
ASPECT = 6 / 5
OUT_W = 1500


def main():
    hero = Image.open(SRC / 'compressor_hero.png').convert('RGBA')
    pins = json.loads((SRC / 'compressor_hero_pins.json').read_text(encoding='utf-8'))
    W, H = hero.size
    a = np.array(hero)[:, :, 3]
    ys, xs = np.where(a > 200)                      # 그림자(반투명)는 빼고 기계만
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.02 * H  # 아래 그림자 몫
    h = max((y1 - y0) * 1.16, (x1 - x0) * 1.10 / ASPECT)
    w = h * ASPECT
    box = [int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2)]
    box = [max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3])]
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = OUT_W / bw
    size = (OUT_W, round(bh * scale))
    RES.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    hero.crop(box).resize(size, Image.LANCZOS).save(RES / 'hero_compressor.webp', 'WEBP', quality=92, method=6)

    out_pins = {}
    for k, v in pins.items():
        out_pins[k] = dict(x=round((v['x'] * W - box[0]) / bw, 4), y=round((v['y'] * H - box[1]) / bh, 4))
    light = Image.new('RGBA', hero.size, (243, 245, 247, 255))
    light.alpha_composite(hero)
    for part in PARTS:
        m = Image.open(SRC / f'compressor_mask_{part}.png').convert('RGBA').split()[3]
        white = Image.new('L', m.size, 255)
        Image.merge('RGBA', (white, white, white, m)).crop(box).resize(size, Image.LANCZOS) \
            .save(RES / f'hero_mask_{part.lower()}.webp', 'WEBP', quality=90, method=6)
        # 부위 확대: 표시 지점 중심 정사각형, 부위를 붉게 물들이고 둘레를 빛나게
        p = pins[part]
        px, py = p['x'] * W, p['y'] * H
        ma = np.array(m, dtype=np.float32) / 255
        ys_, xs_ = np.where(ma > 0.5)
        ext = max(xs_.max() - xs_.min(), ys_.max() - ys_.min()) if len(xs_) else 200
        half = int(np.clip(ext * 0.75, 110, 330))
        crop = (int(px - half), int(py - half), int(px + half), int(py + half))
        base = np.array(light, dtype=np.float32)
        tint = np.array([240, 68, 82], dtype=np.float32)   # 결과 화면의 상태 빨강
        rgb = base[:, :, :3] * (1 - ma[:, :, None] * 0.6) + tint * ma[:, :, None] * 0.6
        Image.fromarray(rgb.astype('uint8')).crop(crop).resize((256, 256), Image.LANCZOS) \
            .save(RES / f'part_{part.lower()}.webp', 'WEBP', quality=90, method=6)
    (ASSETS / 'compressor.json').write_text(json.dumps(dict(width=size[0], height=size[1], pins=out_pins), indent=1),
                                            encoding='utf-8')
    print('hero', size, 'box', box)
    for k, v in out_pins.items():
        print(' ', k, v)


if __name__ == '__main__':
    main()
