"""앱 화면 캡처(art/screens/app)로 발표용 그림을 만든다(공기압축기 중심).

입력: bash android/art/result_scenario.sh <WAV 폴더> → bash android/art/app_screens.sh gallery → (초기화) → bash android/art/app_screens.sh all
출력(reports/b-sound/app_screens/)
 - phones/<번호_이름>.png          화면 하나씩 휴대폰 틀에 넣은 그림(투명 배경, 슬라이드에 자유 배치용)
 - slide_1_inspection_flow.png     현장 점검 흐름 6단계
 - slide_2_enroll_flow.png         설비 등록 4단계
 - slide_3_result_levels.png       판정 3단계(정상·주의·이상)
 - slide_4_fault_gallery.png       원인별 고장 부위 3D 표시 7종
 - slide_5_management.png          설비 관리(목록·상세·추세·수리 기록)
 - slide_6_field_ready.png         현장 대응(녹음 품질 검사·오프라인 저장·다른 설비)
 - overview_all_screens.png        전체 화면 한눈에 보기
 - README.md                       그림별 설명과 주의 사항
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from result_slides import BLUE, BODY, FB, FR, GREEN, INK, LINE, RED, SUB, font, num, phone, title  # noqa: E402

SHOTS = HERE / 'screens' / 'app'
OUT = HERE.parents[1] / 'reports' / 'b-sound' / 'app_screens'
W, H = 3840, 2160
AMBER = (255, 149, 0)

CAPTIONS = {
    '01_login': ('로그인', '고객사 코드·담당자 계정으로 들어갑니다'),
    '02_home': ('오늘 순회 점검', '설비별 상태(이상·정상·미점검)와 추세'),
    '03_scan': ('QR로 설비 선택', '설비에 붙은 QR을 비추면 바로 인식'),
    '04_machine': ('설비 상세', '3D 모델·최근 판정·추세'),
    '05_model3d': ('3D 녹음 위치', '돌려 보며 녹음 지점 확인'),
    '06_guide': ('위치 맞추기', '등록 사진과 겹쳐 같은 자리에서 녹음'),
    '07_record': ('10초 녹음', '실시간 스펙트로그램·소리 크기'),
    '08_analyzing': ('휴대폰에서 분석', '인터넷 없이 1초 안에 판정'),
    '09_quality': ('녹음 품질 검사', '소리가 작거나 끊기면 다시 녹음'),
    '10_result_anomaly': ('이상 · 원인 표시', '의심 부위를 3D에 빨갛게'),
    '11_result_normal': ('정상', '평소와 같은 소리'),
    '12_trend': ('상태 추세', 'T² 관리도와 점검 기록'),
    '13_result_caution': ('주의', '관리한계에 가까워짐'),
    '14_repair': ('수리 결과 입력', '실제 원인이 다음 학습 데이터'),
    '15_sync': ('오프라인 저장·동기화', '연결되면 자동 전송'),
    '16_settings': ('설정', '녹음 방식·정상 기준·서버'),
    '17_enroll_info': ('등록 1 · 설비 정보', 'QR·종류·명판 인식'),
    '18_enroll_photo': ('등록 2 · 녹음 위치', '사진 위에 녹음 지점 표시'),
    '19_enroll_condition': ('등록 3 · 운전 조건', '조건별로 정상 기준을 따로'),
    '20_enroll_record': ('등록 4 · 정상 소리', '정상 녹음 20개로 기준 생성'),
    '21_machine_fan': ('송풍기 상세', '다른 설비도 같은 방식'),
    '22_machine_gearbox': ('기어박스 상세', '다른 설비도 같은 방식'),
}

GALLERY = [  # (캡처, 부위, 고장, 확률, 관리한계 대비)
    ('10_result_anomaly', '흡입 밸브', '누설', 81, 12.4),
    ('gallery_LOV', '토출 밸브', '누설', 90, 13.0),
    ('gallery_NRV', '역지 밸브', '작동 이상', 93, 14.1),
    ('gallery_Piston', '피스톤 링', '마모', 93, 8.4),
    ('gallery_Flywheel', '플라이휠', '체결·균열', 82, 7.9),
    ('gallery_Riderbelt', '벨트', '장력·마모', 99, 13.0),
    ('gallery_Bearing', '베어링', '손상', 92, 6.4),
]


def shot(name):
    return Image.open(SHOTS / f'{name}.png').convert('RGB')


def blank():
    return Image.new('RGBA', (W, H), (255, 255, 255, 255))


def footnote(c, text):
    ImageDraw.Draw(c).text((160, 2070), text, font=font(FR, 30), fill=SUB)


NOTE = '화면: 개발 중인 안드로이드 앱(에뮬레이터). 판정값은 공개 공기압축기 데이터(Verma et al., 2016) 시험 녹음을 앱이 판정한 결과. 카메라·마이크 화면은 녹음 위치 사진·시험 녹음을 넣어 연출'


def row_slide(names, heading, sub, fname, width, arrows=True, top=330, accent=None):
    c = blank()
    title(c, heading, sub)
    phones = [phone(shot(n), width) for n in names]
    pw = phones[0].width
    pad0 = round(90 * width / 1080)
    content = phones[0].height - pad0 + 120
    top = int(max(top, 300 + (H - 300 - 110 - content) / 2 - pad0))   # 제목 아래 남는 높이의 가운데
    gap = (W - 2 * 110 - len(phones) * pw) / max(1, len(phones) - 1)
    d = ImageDraw.Draw(c)
    pad = round(90 * width / 1080)
    for i, (p, n) in enumerate(zip(phones, names)):
        x = int(110 + i * (pw + gap))
        c.alpha_composite(p, (x, top))
        d = ImageDraw.Draw(c)
        cx = x + pw / 2
        y = top + p.height - pad + 26
        h1, h2 = CAPTIONS[n]
        f1, f2 = font(FB, 42), font(FR, 31)
        t1 = d.textlength(h1, font=f1)
        col = accent[i] if accent else INK
        num(d, cx - t1 / 2 - 40, y + 27, i + 1, r=22, color=col)
        d.text((cx - t1 / 2, y), h1, font=f1, fill=INK)
        t2 = d.textlength(h2, font=f2)
        d.text((cx - t2 / 2, y + 64), h2, font=f2, fill=BODY)
        if arrows and i < len(phones) - 1:
            ax = x + pw - pad + (gap + 2 * pad) / 2
            ay = top + p.height / 2
            d.polygon([(ax - 14, ay - 24), (ax + 14, ay), (ax - 14, ay + 24)], fill=LINE)
    footnote(c, NOTE)
    c.convert('RGB').save(OUT / fname, optimize=True)
    print(fname)


def gallery_slide():
    c = blank()
    title(c, '원인별 고장 부위 3D 표시', '원인 분류 1순위 부위를 3D 모델에 빨갛게 칠합니다 · 고장 7종의 시험 녹음을 앱에서 판정한 결과')
    d = ImageDraw.Draw(c)
    cw, ch = 820, 700
    gx, gy = 150, 330
    for i, (name, part, fault, p, ratio) in enumerate(GALLERY):
        col, row = i % 4, i // 4
        x = gx + col * (cw + 40)
        y = gy + row * (ch + 50)
        im = shot(name).crop((40, 678, 1040, 1520))            # 3D 카드 영역(1080×2400 화면 좌표)
        im = im.resize((cw, int(im.height * cw / im.width)), Image.LANCZOS)
        card = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        m = Image.new('L', (cw, ch), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, ch - 1], 36, fill=255)
        base = Image.new('RGB', (cw, ch), (255, 255, 255))
        base.paste(im.crop((0, 0, cw, min(im.height, ch - 130))), (0, 0))
        card.paste(base, (0, 0), m)
        c.alpha_composite(card, (x, y))
        d = ImageDraw.Draw(c)
        d.rounded_rectangle([x, y, x + cw, y + ch], 36, outline=(229, 232, 235), width=3)
        d.text((x + 34, y + ch - 116), part, font=font(FB, 46), fill=INK)
        d.text((x + 34, y + ch - 52), f'{fault} 의심 · 관리한계의 {ratio:.1f}배', font=font(FR, 30), fill=BODY)
        pt = f'{p}%'
        tw = d.textlength(pt, font=font(FB, 52))
        d.text((x + cw - 34 - tw, y + ch - 110), pt, font=font(FB, 52), fill=RED)
    # 여덟째 칸: 설명
    x, y = gx + 3 * (cw + 40), gy + (ch + 50)
    d.rounded_rectangle([x, y, x + cw, y + ch], 36, fill=(246, 247, 249))
    lines = ['고장 부위별로 3D 메시를 나눠 두고,', '원인 분류기가 고른 1순위 부위만', '빨간 재질로 바꿉니다.', '', '손가락으로 돌리고 확대해', '부위를 직접 확인할 수 있습니다.']
    yy = y + 110
    d.text((x + 50, y + 40), '어떻게 표시하나', font=font(FB, 46), fill=INK)
    for ln in lines:
        d.text((x + 50, yy), ln, font=font(FR, 34), fill=BODY)
        yy += 56
    footnote(c, '확률 = 원인 분류기(분류 트리 300개) 투표 비율. 공개 공기압축기 데이터(Verma et al., 2016)의 시험 녹음(녹음 번호 192)을 앱에서 판정한 실제 값')
    c.convert('RGB').save(OUT / 'slide_4_fault_gallery.png', optimize=True)
    print('slide_4_fault_gallery.png')


def overview():
    names = list(CAPTIONS)
    cols = 8
    pw = 400
    ph = phone(shot(names[0]), pw)
    rows = (len(names) + cols - 1) // cols
    cell_w, cell_h = ph.width, ph.height + 110
    c = Image.new('RGBA', (cols * cell_w + 100, rows * cell_h + 100), (255, 255, 255, 255))
    d = ImageDraw.Draw(c)
    for i, n in enumerate(names):
        p = phone(shot(n), pw)
        x = 50 + (i % cols) * cell_w
        y = 50 + (i // cols) * cell_h
        c.alpha_composite(p, (x, y))
        d = ImageDraw.Draw(c)
        t = f'{n[:2]}  {CAPTIONS[n][0]}'
        tw = d.textlength(t, font=font(FB, 30))
        d.text((x + cell_w / 2 - tw / 2, y + p.height - 20), t, font=font(FB, 30), fill=INK)
    c.convert('RGB').save(OUT / 'overview_all_screens.png', optimize=True)
    print('overview_all_screens.png')


def readme():
    lines = ['# 발표용 앱 화면(공기압축기 중심)', '',
             '모두 `android/art/app_slides.py`가 에뮬레이터 캡처(`android/art/screens/app`)로 만든 그림이다. 휴대폰 단독 그림은 `phones/`(투명 배경).', '',
             '## 슬라이드용', '',
             '| 파일 | 내용 |', '|---|---|',
             '| slide_1_inspection_flow.png | 현장 점검: QR → 3D 녹음 위치 → 위치 맞추기 → 10초 녹음 → 휴대폰 분석 → 결과 |',
             '| slide_2_enroll_flow.png | 설비 등록: 설비 정보 → 녹음 위치 사진 → 운전 조건 → 정상 소리 20개 |',
             '| slide_3_result_levels.png | 판정 3단계: 정상 · 주의 · 이상(원인 부위 3D 표시) |',
             '| slide_4_fault_gallery.png | 원인별 고장 부위 3D 표시 7종(흡입·토출·역지 밸브, 피스톤 링, 플라이휠, 벨트, 베어링) |',
             '| slide_5_management.png | 설비 관리: 오늘 순회 목록 · 설비 상세 · 상태 추세 · 수리 결과 입력 |',
             '| slide_6_field_ready.png | 현장 대응: 녹음 품질 검사 · 오프라인 저장/동기화 · 송풍기 · 기어박스 |',
             '| overview_all_screens.png | 전체 22개 화면 한눈에 |', '',
             '## 화면별', '', '| 번호 | 화면 | 설명 |', '|---|---|---|']
    for n, (h1, h2) in CAPTIONS.items():
        lines.append(f'| {n[:2]} | {h1} | {h2} |')
    lines += ['', '## 발표 때 주의', '',
              '- 판정 숫자(T², 관리한계, 원인 확률)는 공개 공기압축기 데이터의 **시험용 실제 녹음**을 앱이 판정한 값이다. 점검 날짜·시각은 시연용으로 정했다.',
              '- 카메라 화면(QR 스캔, 위치 맞추기)은 에뮬레이터에 실제 설비가 없어 녹음 위치 사진·QR 스티커 그림을 카메라 대신 넣었다(디버그 빌드 시연 입력). 위치 맞추기 일치도(87%)도 시연 값이다.',
              '- 녹음 화면은 시험 정상 녹음을 마이크 대신 실시간으로 흘려 넣었다. 녹음 품질 검사 화면은 에뮬레이터 마이크(무음)로 실제로 불합격한 결과다.',
              '- 설비 등록 화면의 입력값(AC-03, 공기압축기 3호기 등)은 미리 채운 예시다.',
              '- 지난 점검 중 10/21(T² 177)은 실제 오경보다(시험 정상 녹음 196번).',
              '- 송풍기·기어박스 3D 모델은 DCASE 녹음 장비를 본뜬 것이 아니라 일반 산업용 형태다.',
              '- 실제 휴대폰 실기 시험은 아직 하지 않았다.']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('README.md')


def main():
    (OUT / 'phones').mkdir(parents=True, exist_ok=True)
    for n in CAPTIONS:
        phone(shot(n), 1080).save(OUT / 'phones' / f'{n}.png')
    for g in GALLERY[1:]:
        phone(shot(g[0]), 1080).save(OUT / 'phones' / f'{g[0]}.png')
    row_slide(['03_scan', '05_model3d', '06_guide', '07_record', '08_analyzing', '10_result_anomaly'],
              '현장 점검 흐름', 'QR을 비추고 지정 위치에서 10초 녹음하면, 휴대폰이 바로 판정합니다', 'slide_1_inspection_flow.png', 455)
    row_slide(['17_enroll_info', '18_enroll_photo', '19_enroll_condition', '20_enroll_record'],
              '설비 등록', '처음 방문 때 설비 정보와 녹음 위치를 정하고, 정상 소리로 이 설비만의 기준을 만듭니다', 'slide_2_enroll_flow.png', 600)
    row_slide(['11_result_normal', '13_result_caution', '10_result_anomaly'],
              '판정 3단계', '정상 기준(관리한계)과 비교해 정상 · 주의 · 이상으로 알려 줍니다', 'slide_3_result_levels.png', 640,
              arrows=False, accent=[GREEN, AMBER, RED])
    gallery_slide()
    row_slide(['02_home', '04_machine', '12_trend', '14_repair'],
              '설비 관리', '오늘 점검할 설비, 설비별 상태와 추세, 수리 결과까지 한곳에서 관리합니다', 'slide_5_management.png', 600, arrows=False)
    row_slide(['09_quality', '15_sync', '21_machine_fan', '22_machine_gearbox'],
              '현장에서 믿고 쓰도록', '잘못된 녹음은 판정하지 않고, 인터넷이 없어도 저장하며, 다른 설비도 같은 방식으로 씁니다', 'slide_6_field_ready.png', 600, arrows=False)
    overview()
    readme()


if __name__ == '__main__':
    main()
