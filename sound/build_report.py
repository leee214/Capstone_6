"""중간고사 대체 테크니컬 리포트(Word) 생성. 수치는 reports/b-sound/의 results.json, dcase-*.json에서 읽는다.

출력: docs/report/중간_테크니컬리포트_소리기반_설비진단.docx
"""
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / 'reports/b-sound/results.json').read_text(encoding='utf-8'))
DC = json.loads((ROOT / 'reports/b-sound/dcase-engine.json').read_text(encoding='utf-8'))
DX = json.loads((ROOT / 'reports/b-sound/dcase-results.json').read_text(encoding='utf-8'))
FIG = ROOT / 'reports/b-sound'
OUT = ROOT / 'docs/report/중간_테크니컬리포트_소리기반_설비진단.docx'
FONT = '맑은 고딕'
BODY = 9


def pct(v, d=1):
    return f'{v * 100:.{d}f}%'


def style_run(run, size=BODY, bold=False, italic=False, color=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run._element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return run


SYMBOL = re.compile('(X̄̄|X̄|R̄|X̿)')


def add_text(p, text, size=BODY, bold=False, italic=False):
    """X̄·R̄ 같은 결합 기호는 맑은 고딕에 없어서 Cambria Math로 따로 쓴다."""
    for piece in SYMBOL.split(text):
        if not piece:
            continue
        run = style_run(p.add_run(piece), size, bold, italic)
        if SYMBOL.fullmatch(piece):
            run.font.name = 'Cambria Math'
            run._element.rPr.rFonts.set(qn('w:hAnsi'), 'Cambria Math')
    return p


def para(doc, text='', size=BODY, bold=False, align=None, space_after=2, indent=False, italic=False):
    p = doc.add_paragraph()
    fmt = p.paragraph_format
    fmt.space_after = Pt(space_after)
    fmt.space_before = Pt(0)
    fmt.line_spacing = 1.08
    if indent:
        fmt.first_line_indent = Pt(size)
    if align:
        p.alignment = align
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if text:
        add_text(p, text, size, bold, italic)
    return p


def rich(doc, parts, size=BODY, indent=True):
    """parts: [(text, bold)]"""
    p = para(doc, size=size, indent=indent)
    for text, bold in parts:
        style_run(p.add_run(text), size, bold)
    return p


def heading(doc, text, level=1):
    size = 10.5 if level == 1 else 9.5
    p = para(doc, text, size=size, bold=True, space_after=3)
    p.paragraph_format.space_before = Pt(6 if level == 1 else 3)
    p.paragraph_format.keep_with_next = True  # 제목이 단 끝에 홀로 남지 않게
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def equation(doc, text):
    p = para(doc, text, size=BODY, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=3, italic=False)
    return p


def caption(doc, text):
    return para(doc, text, size=8, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)


def figure(doc, path, width_cm, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, text)


def set_cell_shading(cell, hex_color):
    tc_pr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_color)
    tc_pr.append(shd)


def table(doc, rows, widths_cm, title, header_rows=1, size=7.5):
    cap = caption(doc, title)
    cap.paragraph_format.space_after = Pt(2)
    cap.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Cm(widths_cm[j])
            cell.text = ''
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            add_text(p, str(value), size, bold=i < header_rows)
            if i < len(rows) - 1:
                p.paragraph_format.keep_with_next = True  # 표가 단·쪽에서 갈라지지 않게
            if i < header_rows:
                set_cell_shading(cell, 'E8EEF7')
        tr_pr = t.rows[i]._tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit')
        tr_pr.append(cant)
    para(doc, '', size=4, space_after=4)
    return t


def set_columns(section, num):
    cols = section._sectPr.find(qn('w:cols'))
    if cols is None:
        cols = OxmlElement('w:cols')
        section._sectPr.append(cols)
    cols.set(qn('w:num'), str(num))
    cols.set(qn('w:space'), '425')


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    set_columns(sec, 1)

    # 제목 영역(1단)
    para(doc, '휴대폰 녹음 기반 설비 소리 진단 서비스:', 15, True, WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, '설비별 정상 기준 이상 탐지와 단계적 원인 판별', 15, True, WD_ALIGN_PARAGRAPH.CENTER, 6)
    para(doc, '[저자명]°, [저자명], [저자명], [저자명]', 10, False, WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, '[소속 대학교] [학과]  /  Factory Guardian 팀', 9, False, WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, '[이메일]', 8.5, False, WD_ALIGN_PARAGRAPH.CENTER, 6)
    para(doc, 'Smartphone-Based Acoustic Diagnosis Service for Factory Equipment:', 10.5, True,
         WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, 'Per-Machine Anomaly Detection and Staged Fault Cause Identification', 10.5, True, WD_ALIGN_PARAGRAPH.CENTER, 8)

    s4 = R['S4_anomaly']; s3b = R['S3_block_split']
    fan_a, gear_a = DC['fan']['A_clip_t2'], DC['gearbox']['A_clip_t2']
    t2_aucs = [v[d]['auc'] for v in (fan_a, gear_a) for d in ('source', 'target_registered')]
    all_aucs = [DC[m][k][d]['auc'] for m in ('fan', 'gearbox') for k in DC[m] for d in ('source', 'target_registered')]
    abstract = (
        '공장 설비의 주요 불량은 운전 소리의 변화로 먼저 나타나지만, 중소 공장은 상시 감시 센서 없이 숙련자의 청각에 의존하는 '
        '순회 점검을 하고 있다. 본 연구는 고객 공장을 방문해 설비를 등록하고, 현장 담당자가 휴대폰으로 10초 녹음하면 진단 '
        '결과를 제공하는 1:1 맞춤형 소리 진단 서비스를 제안한다. 불량 소리는 처음부터 확보하기 어려우므로, 등록 직후에는 정상 '
        '소리만으로 정상·이상 판정과 추세를 제공하고, 수리 피드백으로 원인별 불량 소리가 모이면 원인 분류기를 자동으로 학습·검증해 '
        '바로 적용하는 단계적 구조로 설계하였다. 진단 엔진은 단시간 푸리에 변환 기반 로그 멜 특징, 마할라노비스 거리 기반 Hotelling T² 관리도를 이용한 설비별 '
        '정상 기준 이상 탐지, 원인 분류기로 구성된다. 공개 실측 공기압축기 데이터(정상 및 불량 7종, 1,800개)를 1호 고객 설비로 '
        f'삼아 구현한 결과, 녹음 번호 구간으로 나눈 시험에서 원인 8종 분류 정확도 {pct(s3b["logistic"]["accuracy"])}, 정상 소리만 '
        f'학습한 이상 탐지 AUC {s4["mahalanobis_t2"]["auc_all"]:.3f}를 얻었고, 관리한계 기준 정상 오경보율은 '
        f'{pct(s4["mahalanobis_t2"]["rule_flag_rate"]["normal"])}로 단변량 X̄-R 관리도({pct(s4["xbar_r"]["rule_flag_rate"]["normal"])})보다 '
        f'낮았다. 실제 공장 소음이 섞인 팬·기어박스 데이터(DCASE 2025)에서는 새 운전 조건의 정상 녹음 10개로 조건별 기준을 '
        f'다시 정하면 팬의 정상 오경보율이 {pct(fan_a["target_before"]["false_alarm"], 0)}에서 '
        f'{pct(fan_a["target_registered"]["false_alarm"], 0)}로 줄었으나, T² 이상 탐지 AUC는 {min(t2_aucs):.2f}~{max(t2_aucs):.2f}에 '
        '머물러 소음이 큰 환경을 위한 특징 개선이 필요함을 확인하였다.')
    p = para(doc, size=8.5, space_after=6)
    style_run(p.add_run('요  약  '), 8.5, True)
    add_text(p, abstract, 8.5)

    figure(doc, FIG / 'fig1_service_flow.png', 16.5, '그림 1  제안 서비스 흐름과 진단 엔진 구성')

    # 본문(2단)
    body = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(body, 2)

    heading(doc, '1. 서 론')
    para(doc, '공기압축기, 펌프, 모터, 기어박스 같은 공장 설비의 불량은 공기 누설, 마찰, 충격, 맞물림 이상처럼 운전 소리의 '
         '변화로 먼저 드러난다. 현장에서는 숙련 정비 인력이 귀로 듣고 이상을 판단해 왔으나, 판단 기준이 사람마다 다르고 '
         '기록이 남지 않는다. 진동 센서 기반 상시 감시 제품은 설비마다 센서 설치와 관리가 필요해 중소 공장에서는 도입이 '
         '어렵고, 대부분 정기 순회 점검에 의존한다.', indent=True)
    para(doc, '본 연구는 순회 점검 현장에서 바로 쓸 수 있는 소리 기반 설비 진단 서비스를 설계하고 구현한다. 사용자가 혼자 '
         '설치해 쓰는 범용 앱이 아니라, 서비스 제공자가 고객 공장을 방문해 설비를 등록하고 설비 전용 모델을 구축하는 1:1 '
         '맞춤형 서비스이다. 고객 설비를 일부러 고장 낼 수 없으므로 불량 소리는 운영 중에 모은다. 주요 기여는 다음과 같다. '
         '(1) 정상 소리만으로 시작해 수리 피드백으로 원인 판별까지 넓혀 가는 단계적 서비스 구조를 정의한다. (2) 푸리에 변환 기반 특징, Hotelling T² 관리도, 원인 '
         '분류기를 결합한 진단 엔진을 구현하고 기존 기법과 비교한다. (3) 공개 실측 데이터로 원인 판별과 이상 탐지 성능을 검증하고, 공장 '
         '소음과 운전 조건 변화 속 이상 탐지 성능과 조건별 기준 등록의 효과를 정량적으로 분석한다.', indent=True)

    heading(doc, '2. 관련 연구')
    para(doc, '휴대폰으로 설비 소리를 녹음해 진단하는 연구는 공기압축기, 베어링, 엔진에서 보고되었다. Verma 등[3]은 산업용 '
         '공기압축기의 소리로 고장 상태를 인식하는 Android 앱을 만들어 실시간으로 시험하였고, 분류 정확도 94.75% 이상을 '
         '보고하였다. 같은 연구진은 이후 불량 7종을 직접 만들어 녹음한 데이터를 공개하였으며[1], 본 연구의 1호 설비 데이터가 '
         '이것이다. ABB 연구진[4, 5]은 손에 든 휴대폰으로 녹음한 소리로 구름 베어링 결함을 검출하였다. 휴대폰 마이크는 베어링 '
         '결함 주파수가 주로 있는 200 Hz 이하의 응답이 매우 약하지만, 적절한 신호 처리를 거치면 결함 유무를 판별할 수 있음을 '
         '보였다. Siegel 등[6]은 통제되지 않은 환경에서 스마트폰으로 녹음한 엔진 소리에 푸리에·웨이블릿·MFCC 특징과 선형 SVM을 '
         '적용해 실화(misfire)를 99% 이상의 정확도로 검출하였다.', indent=True)
    para(doc, '특허로는 Prophecy Sensors의 미국 공개특허[7]가 정비 기술자가 스마트폰 앱으로 설비의 소리와 사진을 수집해 '
         '클라우드에서 분석하는 방법을 제시하였다. 부품 상태가 좋을 때의 녹음을 기준으로 삼고, 부분 조립품별 고장 가능성을 '
         '0~100의 게이지로 보여주며, 기술자가 현장 관찰과 다른 값을 고치면 이를 학습에 반영한다. Grundfos의 미국 등록특허[8]는 '
         '휴대 기기의 마이크로 펌프 소리를 비접촉 측정하고, 축 회전 속도 추정과 스펙트럼·포락선 분석을 거쳐 펌프 형식·모델별로 '
         '저장된 소리 패턴과 비교해 베어링 손상, 캐비테이션, 건운전, 불균형 등을 인식한다. 정상 소리만으로 이상을 찾는 비지도 '
         '이상 탐지는 DCASE Challenge Task 2[2]에서 평가 체계가 정립되었으며, 운전 조건과 주변 소음이 바뀌는 상황에 적은 정상 '
         '녹음으로 대응하는 것이 주요 과제로 다루어진다. 다만 불량 원인은 다루지 않는다.', indent=True)
    para(doc, '기존 연구는 대부분 미리 학습한 분류기로 정해진 고장을 판별하거나[3, 6], 제조사가 자사 제품의 소리 패턴을 갖추고 '
         '있어야 한다[8]. 그러나 실제 고객 설비는 제조사가 다양하고 불량 소리를 처음부터 확보하기 어렵다. 본 연구는 설비마다 '
         '정상 소리만으로 통계적 관리한계를 갖는 정상 기준을 만들어 등록 직후부터 이상을 판정하고, 수리 피드백으로 쌓인 불량 '
         '소리가 원인별 녹음 수와 운전 조건 범위 기준을 채우면 원인 분류기를 검증 후 자동으로 적용하는 단계적 구조를 제안한다는 '
         '점에서 차이가 있다.', indent=True)

    heading(doc, '3. 제안 방법')
    heading(doc, '3.1 서비스 구성', 2)
    para(doc, '그림 1과 같이 서비스는 ① 상담·현장 진단, ② 설비 등록(QR 코드, 사양, 녹음 위치 지정), ③ 운전 조건별 정상 소리 '
         '확보, ④ 설비 전용 모델 구축, ⑤ 앱 제공·순회 점검, ⑥ 수리 피드백·모델 고도화, ⑦ 정기 방문·재보정으로 구성된다. '
         '현장 담당자는 QR 코드로 설비를 선택하고 지정 위치에서 10초 녹음한다. 제공 범위는 데이터에 따라 넓어진다. 등록 '
         '직후에는 정상 소리만으로 만든 정상 기준으로 정상·이상 판정, 달라진 주파수 대역, 기본 점검 항목, 지난 점검 대비 추세를 '
         '제공한다(1단계). 운영 중에는 수리할 때마다 실제 원인과 수리 전후 녹음을 입력받아 원인 정답이 달린 불량 소리로 '
         '쌓는다(2단계). 원인별 녹음 수와 운전 조건 범위가 기준을 채우면 원인 분류기를 자동으로 학습하고, 녹음 순서 기준 '
         '검증을 통과하면 바로 적용해 원인 후보와 점검 항목을 제공한다(3단계). 같은 기종 고객이 늘면 기종 단위 모델로 '
         '신규 고객에게도 제공한다.', indent=True)

    heading(doc, '3.2 데이터', 2)
    table(doc, [
        ['구분', '공기압축기[1]', '팬·기어박스[2]'],
        ['역할', '1호 고객 설비(1·3단계)', '공장 소음·조건 변화(1단계)'],
        ['상태', '정상 + 불량 7종', '정상 + 이상(종류 미표시)'],
        ['규모', '상태당 225개, 총 1,800개', '기계당 학습 정상 1,000개, 시험 200개'],
        ['조건', '단일 운전 조건', '기준 조건 + 새 조건'],
        ['신호', '16 kHz, 3.125초', '16 kHz, 10초'],
        ['라이선스', '인용·고지 조건 허용', 'CC BY-NC-SA 4.0'],
    ], [1.6, 3.0, 3.4], '표 1  사용 데이터')
    para(doc, '공기압축기 불량은 흡입 밸브 누설(LIV), 토출 밸브 누설(LOV), 역지 밸브(NRV), 피스톤 링, 플라이휠, 라이더 벨트, '
         '베어링이다. 팬·기어박스는 DCASE 2025 Challenge Task 2 개발 데이터로, 기계마다 한 대를 녹음하고 같은 기계를 일부러 '
         '손상시켜 이상 소리를 얻었으며, 실제 공장에서 녹음한 소음이 섞인 상태로 제공된다[2]. 학습용은 기준 조건 정상 990개와 '
         '새 조건 정상 10개, 시험용은 조건별 정상 50개와 이상 50개이다. 팬은 섞인 공장 소음의 종류(기준 3종, 새 조건 2종)가, '
         '기어박스는 운전 조건 속성(기준 6종, 새 조건 3종)이 조건에 따라 다르다. 모든 데이터는 공식 배포본의 크기와 해시를 '
         '확인하였다.', indent=True)

    heading(doc, '3.3 푸리에 변환 기반 특징 추출', 2)
    para(doc, '소리 x[n]을 길이 N = 1024(64 ms), 50% 겹침, Hann 창으로 나누어 단시간 푸리에 변환을 계산한다.', indent=True)
    equation(doc, 'X[m, k] = Σₙ x[n + mH] · w[n] · e^(−j2πkn/N)')
    para(doc, '파워 |X|²에 64개 삼각형 멜 필터를 곱한 뒤 로그를 취해 로그 멜 스펙트로그램을 얻고, 대역별 시간 평균·표준편차와 '
         'RMS를 합친 129차원 벡터를 클립 특징으로 쓴다. 주파수 해상도는 Δf = fs/N ≈ 15.6 Hz이다. 상태별 소리 지문은 Welch '
         '방법[11]의 평균 파워 스펙트럼 밀도로 비교한다.', indent=True)

    heading(doc, '3.4 설비별 정상 기준과 이상 탐지', 2)
    para(doc, '등록 단계의 정상 소리만으로 설비별 정상 기준을 만든다. 정상 특징의 평균 μ와 공분산 Σ를 추정하고, 새 녹음의 '
         '특징 x에 대해 마할라노비스 거리의 제곱인 Hotelling T² 통계량[10]을 이상 점수로 쓴다.', indent=True)
    equation(doc, 'T²(x) = (x − μ)ᵀ Σ⁻¹ (x − μ)')
    para(doc, '특징 차원(129)에 비해 등록 녹음 수가 많지 않으므로 공분산은 Ledoit-Wolf 축소 추정[9]으로 안정화한다. 관리한계 '
         'UCL은 등록 단계에서 따로 남겨 둔 검증용 정상 녹음 T²의 99번째 백분위수로 정하고, UCL을 넘으면 이상으로 판정한다. '
         '순회 점검마다의 T²를 같은 관리도에 이어 찍으면 설비 상태의 추세가 된다. 운전 조건이나 주변 소음이 바뀌면 그 조건의 '
         '정상 녹음으로 중심 μ와 UCL을 새로 정하고 공분산은 공유한다(조건별 기준). 새 조건의 UCL은 등록 녹음 각각을 나머지 '
         '녹음의 평균으로 평가한 T²의 최댓값으로 정한다. T² 관리도는 단변량 X̄ 관리도를 여러 특징으로 '
         '확장한 통계적 공정 관리 기법으로, 특징 사이의 상관을 함께 반영한다. 비교 기법으로 구간별 대역 에너지의 X̄-R 관리도, '
         'PCA(분산 95%) 복원 오차, 오토인코더(129-64-16-64-129) 복원 오차, k-최근접 이웃 거리를 평가한다.', indent=True)

    heading(doc, '3.5 원인 분류', 2)
    para(doc, '원인 분류기가 적용된 설비(3단계)에서는 이상으로 판정된 녹음을 원인 정답이 달린 데이터로 학습한 분류기로 '
         '판별한다. 현 단계에서는 로지스틱 회귀와 랜덤 포레스트(300그루)를 비교하였다. 이후 확신도 보정과 판단 보류를 추가하고, 원인별 T²로 어느 원인에도 가깝지 '
         '않은 녹음은 미등록 유형의 이상으로 구분한다.',
         indent=True)

    heading(doc, '3.6 학습 절차와 모델 선택 근거', 2)
    table(doc, [
        ['구분', '이상 탐지(1단계)', '원인 분류(3단계)'],
        ['모델', 'Hotelling T² 관리도', '랜덤 포레스트'],
        ['학습 데이터', '정상 소리만', '원인 정답이 달린 정상·불량 소리'],
        ['전처리', '정상 학습분의 평균·표준편차로 표준화', '없음(트리 모델)'],
        ['학습', 'μ, Σ 추정(Ledoit-Wolf), 반복 학습 없음', '결정 트리 300그루, 깊이 제한 없음'],
        ['판정', 'T² > UCL(검증 정상 T²의 99번째 백분위수)', '트리 투표 비율이 가장 높은 원인'],
        ['조건 추가', '새 조건 정상 녹음으로 μ, UCL 재설정', '조건 범위 기준 충족 시 재학습'],
        ['비교 모델', 'X̄-R, PCA, 오토인코더, kNN', '로지스틱 회귀(표준화, L2)'],
    ], [1.6, 3.3, 3.1], '표 2  모델과 학습 설정')
    para(doc, '공기압축기는 상태별 녹음을 번호 순서대로 앞 70%는 학습, 다음 15%는 검증, 마지막 15%는 시험에 쓴다. 이상 '
         '탐지는 학습 구간의 정상 녹음으로 기준을 만들고 검증 구간의 정상 녹음으로 UCL을 정한다. '
         '원인 분류는 학습·검증 구간(85%)으로 학습하고 시험 구간으로 평가한다. 팬·기어박스는 기준 조건 정상 990개 중 번호를 '
         '11로 나눈 나머지가 10인 90개로 UCL을 정하고 나머지 900개로 기준을 만들며, 새 조건은 정상 10개로 등록한다. '
         '시험 녹음은 모델 학습과 관리한계 설정에 쓰지 않는다. 오토인코더(129-64-16-64-129)는 Adam(학습률 10⁻³)으로 '
         '300회 학습하였다.', indent=True)
    para(doc, '이상 탐지에 T² 관리도를 쓴 이유는 네 가지이다. 첫째, 정상 소리만 필요해 불량 소리가 없는 등록 직후에 바로 쓸 수 '
         '있다. 둘째, 추정할 것이 평균과 공분산뿐이어서 반복 학습이 필요 없고 등록 녹음이 많지 않아도 동작한다. 특징 차원(129)이 '
         '정상 학습 녹음 수와 비슷해 표본 공분산의 역행렬이 불안정하므로 Ledoit-Wolf 축소 추정을 쓴다. 셋째, 관리한계를 넘었는지로 '
         '판정하는 통계적 공정 관리 방식이라 현장 담당자에게 판정 근거를 설명하기 쉽고, 새 운전 조건은 정상 녹음 몇 개로 중심과 '
         '관리한계만 다시 정하면 된다. 넷째, 공기압축기에서 비교 기법 중 관리한계 기준 오경보가 가장 적었다(4.5절).', indent=True)
    para(doc, '원인 분류에 랜덤 포레스트를 쓴 이유는 설비 한 대에서 모을 수 있는 원인별 녹음이 적고(공기압축기 데이터도 원인당 '
         '225개) 입력이 129차원 특징 벡터여서, 많은 데이터가 필요한 심층 신경망보다 적은 데이터로 비선형 관계를 학습하는 트리 '
         '앙상블이 알맞기 때문이다. 하이퍼파라미터 조정 없이 기본 설정으로 동작하고 CPU에서 빠르게 학습되어, 3단계에서 데이터가 '
         '쌓일 때마다 서버가 자동으로 다시 학습하기 쉽다. 공기압축기에서 정확도는 로지스틱 회귀 '
         f'{pct(s3b["logistic"]["accuracy"])}, 랜덤 포레스트 {pct(s3b["random_forest"]["accuracy"])}였다. 원인별 투표 비율은 확신도와 '
         '판단 보류의 근거로 쓴다. 로그 멜 스펙트로그램을 입력으로 하는 CNN은 불량 데이터가 충분히 쌓인 뒤 비교할 계획이다.',
         indent=True)

    heading(doc, '4. 실험 결과')
    heading(doc, '4.1 실험 설정', 2)
    para(doc, f'모든 실험은 Intel Core Ultra 5 228V CPU, Python {R["environment"]["python"]}, PyTorch '
         f'{R["environment"]["torch"]} 환경에서 수행하였고, 실행 시간은 공기압축기 실험 {R["runtime_s"]:.0f}초, 팬·기어박스 실험 '
         f'{DC["runtime_s"]:.0f}초였다. 공기압축기 시험 세트는 '
         '상태별로 녹음 번호 순서상 마지막 15%를 사용하였다(4.3절 참조).', indent=True)

    heading(doc, '4.2 상태별 소리 지문', 2)
    figure(doc, FIG / 'fig2_psd.png', 7.4, '그림 2  상태별 평균 파워 스펙트럼 밀도')
    d = R['S1_spectrum']['mean_abs_db_diff_vs_healthy']
    shares = [v['share_above_200Hz'] for v in d.values()]
    rows = [['불량', '0.2~1 kHz', '1~2 kHz', '2~4 kHz', '200 Hz 이상 비중']]
    names = dict(Bearing='베어링', Flywheel='플라이휠', LIV='흡입 밸브', LOV='토출 밸브', NRV='역지 밸브',
                 Piston='피스톤 링', Riderbelt='라이더 벨트')
    for k, v in d.items():
        mid = (v['200-500Hz'] + v['500-1000Hz']) / 2
        rows.append([names[k], f'{mid:.1f}', f'{v["1000-2000Hz"]:.1f}', f'{v["2000-4000Hz"]:.1f}', pct(v['share_above_200Hz'], 0)])
    table(doc, rows, [1.7, 1.5, 1.4, 1.4, 2.0], '표 3  정상 대비 평균 스펙트럼 차이(dB)')
    para(doc, '그림 2와 표 3과 같이 모든 불량에서 정상과의 차이가 2~4 kHz 대역에서 가장 컸고(5.9~11.6 dB), 차이의 '
         f'{pct(min(shares), 0)}~{pct(max(shares), 0)}가 200 Hz 이상에 분포하였다. 휴대폰 마이크는 200 Hz 이하 응답이 약한데[4], '
         '판별 정보 대부분이 그 위 대역에 있으므로 휴대폰 녹음 기반 진단과 스피커 재생 시연의 근거가 된다. 한편 '
         '배포본은 약 4.7 kHz 이상 성분이 거의 없어 전처리 과정에서 대역이 제한된 것으로 보인다.', indent=True)

    heading(doc, '4.3 녹음 순서 의존성 확인', 2)
    adj = R['S2_adjacency']
    ratios = [v['ratio'] for v in adj.values()]
    para(doc, '데이터에는 녹음 세션 정보가 없다. 같은 상태 안에서 번호가 이웃한 녹음 사이의 특징 거리를 무작위 쌍의 거리와 '
         f'비교한 결과 비율이 {min(ratios):.2f}~{max(ratios):.2f}로, 이웃 녹음이 다소 더 비슷하였다. 연속 녹음일 가능성이 '
         '있으므로 무작위 분할 대신 녹음 번호 순서상 앞 85%로 학습하고 마지막 15%로 시험하는 구간 분할을 주 평가로 사용하였다.',
         indent=True)

    heading(doc, '4.4 원인 분류', 2)
    s3r = R['S3_random_split']
    table(doc, [
        ['분할', '모델', '정확도', 'macro-F1'],
        ['무작위', '로지스틱', pct(s3r['logistic']['accuracy']), f'{s3r["logistic"]["macro_f1"]:.3f}'],
        ['무작위', '랜덤 포레스트', pct(s3r['random_forest']['accuracy']), f'{s3r["random_forest"]["macro_f1"]:.3f}'],
        ['구간', '로지스틱', pct(s3b['logistic']['accuracy']), f'{s3b["logistic"]["macro_f1"]:.3f}'],
        ['구간', '랜덤 포레스트', pct(s3b['random_forest']['accuracy']), f'{s3b["random_forest"]["macro_f1"]:.3f}'],
    ], [1.4, 2.4, 1.8, 1.8], '표 4  공기압축기 원인 8종 분류(시험 272개)')
    para(doc, '구간 분할에서도 원인 8종을 거의 완벽하게 판별하였다. 원인별 불량 소리가 확보된 3단계 상태에서는 같은 엔진으로 '
         '등록 설비의 원인을 판별할 수 있음을 보여준다.', indent=True)

    heading(doc, '4.5 설비별 정상 기준 이상 탐지', 2)
    t2r, xrr = s4['mahalanobis_t2']['rule_flag_rate'], s4['xbar_r']['rule_flag_rate']
    table(doc, [
        ['방법', 'AUC', '정상 오경보 / 불량 검출'],
        ['T² 관리도(제안)', f'{s4["mahalanobis_t2"]["auc_all"]:.3f}', f'{pct(t2r["normal"])} / {pct(t2r["fault"], 0)}'],
        ['X̄-R 관리도', f'{s4["xbar_r"]["auc_all"]:.3f}', f'{pct(xrr["normal"])} / {pct(xrr["fault"], 0)}'],
        ['PCA 복원 오차', f'{s4["pca"]["auc_all"]:.3f}', '-'],
        ['오토인코더', f'{s4["autoencoder"]["auc_all"]:.3f}', '-'],
    ], [2.6, 1.6, 3.4], f'표 5  공기압축기 이상 탐지(시험: 정상 {s4["test_counts"]["normal"]}, 불량 {s4["test_counts"]["fault"]})')
    figure(doc, FIG / 'fig3_t2_chart.png', 7.4, '그림 3  Hotelling T² 관리도(공기압축기 시험 녹음)')
    para(doc, '공기압축기에서는 모든 기법이 AUC 0.999 이상으로 불량을 분리하였다(표 5). 그러나 실제 판정에 쓰는 관리한계 '
         f'기준으로 보면 T² 관리도의 정상 오경보율은 {pct(t2r["normal"])}로, 대역별로 따로 한계를 검사하는 X̄-R 관리도'
         f'({pct(xrr["normal"])})보다 낮았다. 그림 3처럼 정상 녹음은 UCL 아래에, 불량 녹음은 UCL 위에 모여 판정 근거를 '
         '하나의 점수로 보여준다.', indent=True)

    heading(doc, '4.6 공장 소음과 운전 조건 변화', 2)
    names6 = dict(A_clip_t2='T²(제안)', B_clip_knn='kNN', C_frame_t2='프레임 T²')
    rows = [['기계', '방법', 'AUC 기준/새', '새 조건 오경보 등록 전→후', '검출 기준/새']]
    for m, mk in (('fan', '팬'), ('gearbox', '기어박스')):
        for k, v in DC[m].items():
            rows.append([mk, names6[k], f'{v["source"]["auc"]:.2f} / {v["target_registered"]["auc"]:.2f}',
                         f'{pct(v["target_before"]["false_alarm"], 0)} → {pct(v["target_registered"]["false_alarm"], 0)}',
                         f'{pct(v["source"]["detection"], 0)} / {pct(v["target_registered"]["detection"], 0)}'])
    table(doc, rows, [1.3, 1.4, 2.0, 2.0, 1.5], '표 6  팬·기어박스 이상 탐지(조건별 시험: 정상 50, 이상 50)')
    det_t2 = [v[d]['detection'] for v in (fan_a, gear_a) for d in ('source', 'target_registered')]
    para(doc, '표 6에서 프레임 T²는 로그 멜 연속 5프레임(320차원)의 프레임별 T²를 녹음 단위로 평균한 것이다. 기준 조건 정상 '
         '녹음만으로 만든 기준을 새 조건에 그대로 쓰면, 섞인 소음이 바뀐 팬에서는 정상 녹음의 '
         f'{pct(fan_a["target_before"]["false_alarm"], 0)}가 이상으로 판정되었다. 새 조건의 정상 녹음 10개로 조건별 기준을 정하자 '
         f'오경보율은 {pct(fan_a["target_registered"]["false_alarm"], 0)}가 되었다. 기어박스는 조건이 바뀌어도 오경보가 늘지 '
         f'않았다. 그러나 모든 방법의 AUC가 {min(all_aucs):.2f}~{max(all_aucs):.2f}로 낮았고, T² 관리도의 관리한계 기준 이상 '
         f'검출률은 {pct(min(det_t2), 0)}~{pct(max(det_t2), 0)}에 그쳤다. 방법 간 우열은 기계마다 달랐으며, 구간별 대역 에너지의 '
         f'X̄-R 관리도는 두 기계 모두 기준 조건 정상 녹음의 {pct(min(DX[m]["methods"]["xbar_r"]["source"]["false_alarm"] for m in ("fan", "gearbox")), 0)}를 '
         '이상으로 판정하였다.', indent=True)

    heading(doc, '5. 고 찰')
    para(doc, '공기압축기는 단일 설비·단일 운전 조건에서 녹음되었고 정상과 불량의 차이가 넓은 대역에 크게 나타나 높은 성능을 '
         '보였다. 공장 소음이 섞인 팬·기어박스에서는 녹음 단위 로그 멜 통계와 프레임 특징 모두 이상을 구분하기 어려웠다. 이 '
         '결과는 서비스 설계에 두 가지를 요구한다. 첫째, 운전 조건이나 주변 소음이 바뀌면 기존 정상 기준을 그대로 쓸 수 없으므로, '
         '설비 등록 때 운전 조건별 정상 녹음을 확보하고 조건이 추가되면 기준을 다시 정한다. 정상 녹음 10개로도 오경보를 '
         '없앨 수 있었다. 둘째, 소음이 큰 현장을 위해서는 대규모 음향 데이터로 사전학습된 임베딩처럼 소음에 강한 특징이 필요하며, '
         '녹음 위치를 기계에 가깝게 지정해 기계 소리의 비중을 높이는 것을 녹음 절차에 포함한다.', indent=True)

    heading(doc, '6. 결론 및 향후 계획')
    para(doc, '본 연구는 정상 소리만으로 시작해 수리 피드백으로 원인 판별까지 넓혀 가는 단계적 소리 진단 서비스를 설계하고, '
         '공개 실측 데이터로 1단계의 T² 관리도 이상 탐지(공기압축기 AUC 1.000)와 3단계의 원인 판별(정확도 100%)이 같은 '
         '엔진에서 동작함을 확인하였다. 공장 소음이 섞인 데이터에서는 조건별 기준 등록으로 오경보를 없앨 수 있었으나 탐지 성능이 '
         '낮아, 소음에 강한 특징이 필요함을 확인하였다. 향후에는 (1) 사전학습 음향 임베딩 기반 특징을 비교하고, (2) 휴대폰 '
         '웹앱과 서비스 서버·관리자 웹을 구현하며, (3) 시험 소리를 실제로 재생해 휴대폰으로 다시 녹음한 실측 시험 세트와 실제 '
         '설비 녹음으로 성능을 검증하고, (4) 확신도 보정과 판단 보류, 미등록 유형 판별을 추가하여 실시간 시연 가능한 시스템을 '
         '완성할 계획이다.', indent=True)

    heading(doc, '참고문헌')
    refs = [
        '[1] N. K. Verma, R. K. Sevakula, S. Dixit, and A. Salour, "Intelligent condition based monitoring using acoustic '
        'signals for air compressors," IEEE Trans. Reliability, vol. 65, no. 1, pp. 291–309, 2016.',
        '[2] T. Nishida, N. Harada, D. Niizumi, D. Albertini, R. Sannino, S. Pradolini, F. Augusti, K. Imoto, K. Dohi, '
        'H. Purohit, T. Endo, and Y. Kawaguchi, "Description and discussion on DCASE 2025 challenge task 2: First-shot '
        'unsupervised anomalous sound detection for machine condition monitoring," arXiv:2506.10097, 2025.',
        '[3] N. K. Verma, R. K. Sevakula, J. K. Gupta, S. Singh, S. Dixit, and A. Salour, "Smartphone application for fault '
        'recognition," Int. J. Smart Sensing and Intelligent Systems, vol. 6, no. 4, pp. 1763–1782, 2013.',
        '[4] M. Orman, P. Rzeszucinski, A. Tkaczyk, K. Krishnamoorthi, C. T. Pinto, and M. Sulowicz, "Bearing fault detection '
        'with the use of acoustic signals recorded by a hand-held mobile phone," Proc. CATCON, pp. 252–256, 2015.',
        '[5] P. Rzeszucinski, M. Orman, C. T. Pinto, A. Tkaczyk, and M. Sulowicz, "Bearing health diagnosed with a mobile '
        'phone," IEEE Industry Applications Magazine, vol. 24, no. 4, pp. 17–23, 2018.',
        '[6] J. E. Siegel, S. Kumar, I. Ehrenberg, and S. Sarma, "Engine misfire detection with pervasive mobile audio," '
        'Proc. ECML PKDD, LNCS, pp. 226–241, 2016.',
        '[7] B. Pal (Prophecy Sensors LLC), "Machine fault detection based on a combination of sound capture and on spot '
        'feedback," US Patent Application US20170178311A1, 2017.',
        '[8] F. Munk, C. L. Mogensen, and J. C. Aarestrup (Grundfos Holding A/S), "Method and system for detection of faults '
        'in pump assembly via handheld communication device," US Patent 10,316,849 B2, 2019.',
        '[9] O. Ledoit and M. Wolf, "A well-conditioned estimator for large-dimensional covariance matrices," J. '
        'Multivariate Analysis, vol. 88, no. 2, pp. 365–411, 2004.',
        '[10] D. C. Montgomery, Introduction to Statistical Quality Control, Wiley.',
        '[11] P. Welch, "The use of fast Fourier transform for the estimation of power spectra," IEEE Trans. Audio '
        'Electroacoustics, vol. 15, no. 2, pp. 70–73, 1967.',
    ]
    for ref in refs:
        p = para(doc, ref, size=7.5, space_after=1)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = Pt(10)  # 맑은 고딕 기본 줄 높이가 커서 고정 줄 간격 사용

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    build()
