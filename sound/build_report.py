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
OUT = ROOT / 'docs/report/중간_테크니컬리포트_소리기반_설비진단.docx'          # 공통 + 개인 리포트
OUT_COMMON = ROOT / 'docs/report/중간_테크니컬리포트_소리기반_설비진단_공통.docx'  # 공통 부분만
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
        # 좁은 2단에서 양쪽 정렬은 긴 어절이 넘어갈 때 단어 사이 공백이 크게 벌어지므로 왼쪽 정렬을 쓴다
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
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


def build(with_personal=True, out=OUT):
    if with_personal and personal_app_report is None:
        return
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    set_columns(sec, 1)

    # 제목 영역(1단)
    para(doc, '휴대폰 녹음 기반 설비 소리 진단 서비스:', 15, True, WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, '설비별 정상 기준 이상 탐지와 단계적 원인 판별', 15, True, WD_ALIGN_PARAGRAPH.CENTER, 6)
    para(doc, '이승현, 전민재, 채동혁, 남관우', 10, False, WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, '서강대학교 컴퓨터공학과  /  6팀', 9, False, WD_ALIGN_PARAGRAPH.CENTER, 6)
    para(doc, 'Smartphone-Based Acoustic Diagnosis Service for Factory Equipment:', 10.5, True,
         WD_ALIGN_PARAGRAPH.CENTER, 0)
    para(doc, 'Per-Machine Anomaly Detection and Staged Fault Cause Identification', 10.5, True, WD_ALIGN_PARAGRAPH.CENTER, 8)

    s4 = R['S4_anomaly']; s3b = R['S3_block_split']
    fan_a, gear_a = DC['fan']['A_clip_t2'], DC['gearbox']['A_clip_t2']
    t2_aucs = [v[d]['auc'] for v in (fan_a, gear_a) for d in ('source', 'target_registered')]
    all_aucs = [DC[m][k][d]['auc'] for m in ('fan', 'gearbox') for k in DC[m] for d in ('source', 'target_registered')]
    abstract = (
        '중소 공장은 상시 감시 센서 없이 숙련자의 청각에 의존하는 순회 점검을 한다. 본 연구는 설비를 방문 등록하고 휴대폰 '
        '10초 녹음으로 진단하는 1:1 맞춤형 소리 진단 서비스를 제안한다. 불량 소리는 처음부터 확보하기 어려우므로 등록 직후에는 '
        '정상 소리만으로 정상·이상 판정과 추세를 제공하고, 수리 피드백으로 원인별 불량 소리가 모이면 원인 분류기를 자동 '
        '학습·검증해 적용한다. 진단 엔진은 STFT 기반 로그 멜 특징, Hotelling T² 관리도 기반 설비별 정상 기준 이상 탐지, 원인 '
        '분류기로 구성된다. 공기압축기 실측 데이터(정상 + 불량 7종, 1,800개)의 녹음 번호 구간 분할 시험에서 원인 8종 분류 '
        f'정확도 {pct(s3b["logistic"]["accuracy"])}, 이상 탐지 AUC {s4["mahalanobis_t2"]["auc_all"]:.3f}, 관리한계 기준 정상 '
        f'오경보율 {pct(s4["mahalanobis_t2"]["rule_flag_rate"]["normal"])}(X̄-R 관리도 '
        f'{pct(s4["xbar_r"]["rule_flag_rate"]["normal"])})를 얻었다. 공장 소음이 섞인 DCASE 2025 팬·기어박스에서는 새 조건 정상 '
        f'녹음 10개로 조건별 기준을 재설정해 팬 오경보율을 {pct(fan_a["target_before"]["false_alarm"], 0)}에서 '
        f'{pct(fan_a["target_registered"]["false_alarm"], 0)}로 줄였으나, T² AUC는 {min(t2_aucs):.2f}~{max(t2_aucs):.2f}로 '
        '소음에 강한 특징이 필요함을 확인하였다.')
    p = para(doc, size=8.5, space_after=6)
    style_run(p.add_run('요  약  '), 8.5, True)
    add_text(p, abstract, 8.5)

    figure(doc, FIG / 'fig1_service_flow.png', 16.5, '그림 1  제안 서비스 흐름과 진단 엔진 구성')

    # 본문(2단)
    body = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(body, 2)

    heading(doc, '1. 서 론')
    para(doc, '공장 설비 불량(누설·마찰·충격·맞물림 이상)은 운전 소리 변화로 먼저 드러난다. 숙련자의 청각 판단은 기준이 사람마다 '
         '다르고 기록이 남지 않으며, 진동 센서 기반 상시 감시는 설비마다 설치·관리 부담이 커 중소 공장은 정기 순회 점검에 '
         '의존한다.', indent=True)
    para(doc, '본 연구는 순회 점검용 소리 진단 서비스를 설계·구현한다. 서비스 제공자가 고객 공장을 방문해 설비를 등록하고 설비 '
         '전용 모델을 구축하는 1:1 방식이며, 불량 소리는 운영 중 수집한다. 기여는 다음과 같다. (1) 정상 소리로 시작해 수리 '
         '피드백으로 원인 판별까지 확장하는 단계적 서비스 구조. (2) 푸리에 변환 특징, Hotelling T² 관리도, 원인 분류기를 결합한 '
         '진단 엔진과 기존 기법 비교. (3) 공개 실측 데이터로 원인 판별·이상 탐지 성능과, 공장 소음·운전 조건 변화에서 조건별 '
         '기준 등록의 효과를 정량 분석.', indent=True)

    heading(doc, '2. 관련 연구')
    para(doc, 'Verma 등[3]은 공기압축기 소리 인식 Android 앱으로 분류 정확도 94.75% 이상을 보고하고, 불량 7종 데이터를 공개하였다'
         '[1](본 연구의 1호 설비 데이터). ABB 연구진[4, 5]은 200 Hz 이하 응답이 약한 휴대폰 마이크로도 신호 처리로 베어링 결함을 '
         '검출하였고, Siegel 등[6]은 스마트폰 엔진 소리에 푸리에·웨이블릿·MFCC 특징과 선형 SVM을 적용해 실화를 99% 이상 '
         '검출하였다. 특허로는 스마트폰으로 소리·사진을 수집해 정상 상태 녹음 대비 부분 조립품별 고장 가능성(0~100)을 표시하고 '
         '기술자 수정값을 학습하는 방법[7], 휴대 기기 마이크로 펌프 소리를 측정해 회전 속도 추정·스펙트럼·포락선 분석 후 기종별 '
         '소리 패턴과 비교해 베어링 손상·캐비테이션·건운전·불균형을 인식하는 방법[8]이 있다. 정상 소리만 쓰는 비지도 이상 탐지는 '
         'DCASE Task 2[2]가 운전 조건·소음 변화에 적은 정상 녹음으로 대응하는 문제로 평가 체계를 정립했으나 불량 원인은 다루지 '
         '않는다.', indent=True)
    para(doc, '기존 방법은 미리 학습한 분류기로 정해진 고장을 판별하거나[3, 6] 제조사의 기종별 소리 패턴이 필요하다[8]. 본 '
         '연구는 제조사와 무관하게 설비마다 정상 소리만으로 통계적 관리한계를 만들어 등록 직후부터 이상을 판정하고, 수리 '
         '피드백으로 쌓인 불량 소리가 원인별 녹음 수·운전 조건 범위 기준을 채우면 원인 분류기를 검증 후 자동 적용한다.',
         indent=True)

    heading(doc, '3. 제안 방법')
    heading(doc, '3.1 서비스 구성', 2)
    para(doc, '서비스는 그림 1과 같이 ① 상담·현장 진단, ② 설비 등록(QR, 사양, 녹음 위치), ③ 운전 조건별 정상 소리 확보, '
         '④ 설비 전용 모델 구축, ⑤ 앱 제공·순회 점검(지정 위치 10초 녹음), ⑥ 수리 피드백·모델 고도화, ⑦ 정기 방문·재보정으로 '
         '구성된다. 제공 범위는 데이터에 따라 확장된다. 1단계(등록 직후): 정상 기준으로 정상·이상 판정, 변화 주파수 대역, 기본 '
         '점검 항목, 추세. 2단계(운영 중): 수리마다 실제 원인과 수리 전후 녹음을 원인 정답 데이터로 축적. 3단계: 원인별 녹음 '
         '수·운전 조건 범위 기준 충족 시 원인 분류기를 자동 학습하고, 녹음 순서 기준 검증 통과 시 적용. 같은 기종 고객이 늘면 '
         '기종 단위 모델로 신규 고객에 제공한다.', indent=True)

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
         '베어링이다. 팬·기어박스(DCASE 2025 Task 2 개발 데이터[2])는 기계당 한 대를 녹음하고 같은 기계를 손상시켜 이상 소리를 '
         '얻었으며, 실제 공장 소음이 섞여 제공된다. 학습용은 기준 조건 정상 990개·새 조건 정상 10개, 시험용은 조건별 정상 50개·'
         '이상 50개이다. 조건 차이는 팬이 섞인 소음 종류(기준 3종, 새 2종), 기어박스가 운전 속성(기준 6종, 새 3종)이다. 모든 '
         '데이터는 공식 배포본의 크기·해시를 확인하였다.', indent=True)

    heading(doc, '3.3 푸리에 변환 기반 특징 추출', 2)
    para(doc, '소리 x[n]을 N = 1024(64 ms), 50% 겹침, Hann 창으로 단시간 푸리에 변환한다.', indent=True)
    equation(doc, 'X[m, k] = Σₙ x[n + mH] · w[n] · e^(−j2πkn/N)')
    para(doc, '파워 |X|²에 64개 삼각형 멜 필터와 로그를 적용하고, 대역별 시간 평균·표준편차와 RMS로 129차원 클립 특징을 '
         '만든다(Δf = fs/N ≈ 15.6 Hz). 상태별 소리 지문은 Welch 평균 파워 스펙트럼 밀도[11]로 비교한다.', indent=True)

    heading(doc, '3.4 설비별 정상 기준과 이상 탐지', 2)
    para(doc, '정상 녹음으로 특징의 평균 μ와 공분산 Σ를 추정하고, 마할라노비스 거리의 제곱인 Hotelling T²[10]를 이상 점수로 '
         '쓴다.', indent=True)
    equation(doc, 'T²(x) = (x − μ)ᵀ Σ⁻¹ (x − μ)')
    para(doc, '특징 차원(129) 대비 녹음 수가 적어 Σ는 Ledoit-Wolf 축소 추정[9]으로 안정화한다. UCL은 별도 검증 정상 녹음 T²의 '
         '99번째 백분위수이며 초과 시 이상으로 판정한다. 점검별 T²를 이어 그리면 상태 추세가 된다. 운전 조건·주변 소음이 바뀌면 '
         '그 조건의 정상 녹음으로 μ와 UCL을 재설정하고 Σ는 공유한다(조건별 기준). 새 조건 UCL은 각 등록 녹음을 나머지 녹음의 '
         '평균으로 평가한 T²의 최댓값이다. T² 관리도는 X̄ 관리도의 다변량 확장으로 특징 간 상관을 반영한다. 비교 기법은 구간별 '
         '대역 에너지 X̄-R 관리도, PCA(분산 95%)·오토인코더(129-64-16-64-129) 복원 오차, k-최근접 이웃 거리이다.', indent=True)

    heading(doc, '3.5 원인 분류', 2)
    para(doc, '3단계 설비는 이상 판정 녹음을 원인 정답 데이터로 학습한 분류기로 판별한다. 로지스틱 회귀와 랜덤 포레스트(300그루)를 '
         '비교하였으며, 확신도 보정·판단 보류와 원인별 T² 기반 미등록 유형 판별을 추가한다.', indent=True)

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
    para(doc, '공기압축기는 상태별 녹음 번호 순서로 학습 70%·검증 15%·시험 15%로 나눈다. 이상 탐지는 학습 정상으로 기준, 검증 '
         '정상으로 UCL을 정하고, 원인 분류는 학습·검증(85%)으로 학습한다. 팬·기어박스는 기준 조건 정상 990개 중 번호를 11로 나눈 '
         '나머지가 10인 90개로 UCL, 나머지 900개로 기준을 만들고, 새 조건은 정상 10개로 등록한다. 시험 녹음은 학습·관리한계 '
         '설정에 쓰지 않는다. 오토인코더는 Adam(학습률 10⁻³)으로 300회 학습하였다.', indent=True)
    para(doc, 'T² 관리도 선택 근거: (1) 정상 소리만 필요해 등록 직후 사용 가능. (2) 평균·공분산 추정만으로 반복 학습이 없고 적은 '
         '녹음에서도 동작(129차원에서 불안정한 역행렬은 Ledoit-Wolf로 안정화). (3) 관리한계 초과 여부로 판정 근거를 설명하기 쉽고 '
         '새 조건은 μ·UCL만 재설정. (4) 공기압축기에서 관리한계 기준 오경보가 가장 적음(4.5절).', indent=True)
    para(doc, '랜덤 포레스트 선택 근거: 설비 한 대의 원인별 녹음이 적고(공기압축기 원인당 225개) 입력이 129차원 벡터여서, 심층 '
         '신경망보다 적은 데이터로 비선형 관계를 학습하는 트리 앙상블이 적합하다. 하이퍼파라미터 조정 없이 CPU에서 빠르게 학습돼 '
         f'3단계 자동 재학습에 유리하다. 공기압축기 정확도는 로지스틱 회귀 {pct(s3b["logistic"]["accuracy"])}, 랜덤 포레스트 '
         f'{pct(s3b["random_forest"]["accuracy"])}였다. 원인별 투표 비율은 확신도·판단 보류의 근거로 쓰며, 로그 멜 입력 CNN은 '
         '불량 데이터 축적 후 비교한다.', indent=True)

    heading(doc, '3.7 현장 앱', 2)
    para(doc, '현장 앱은 안드로이드 네이티브(Kotlin)로 구현하였다. 진단 엔진의 특징 추출·T² 계산을 앱에서 수행해 통신 없이 '
         '판정하고, 서버와는 점검 결과 업로드와 설비별 정상 기준(μ, Σ⁻¹, UCL) 내려받기로만 통신한다. 사용 기술은 표 7, 구현 '
         '화면은 그림 4와 같다.', indent=True)
    wide = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(wide, 1)
    table(doc, [
        ['계층', '기술(버전)', '라이선스', '역할', '상태'],
        ['언어·빌드', 'Kotlin 2.0.21, AGP 8.7.3, Gradle 8.11.1', 'Apache 2.0', 'minSdk 26, targetSdk 35', '적용'],
        ['UI', 'Jetpack Compose(BOM 2024.12), Material 3', 'Apache 2.0', '선언형 화면 19종', '적용'],
        ['화면 이동', 'Navigation Compose 2.8.5', 'Apache 2.0', '경로 기반 화면 전환', '적용'],
        ['상태·의존성', 'Lifecycle ViewModel·StateFlow 2.8.7, Hilt 2.52', 'Apache 2.0', '단방향 상태 흐름, 의존성 주입', '적용'],
        ['3D 렌더링', 'SceneView 2.2.1(Filament 1.52, gltfio)', 'Apache 2.0', 'glTF 2.0 설비 모델·녹음 지점 표시', '적용'],
        ['녹음', 'Android AudioRecord', 'Android 플랫폼', 'UNPROCESSED 소스 PCM 획득', '설계'],
        ['판정 엔진', 'Kotlin 구현(STFT·로그 멜·T²)', '자체', '휴대폰 내 이상 판정', '설계'],
        ['카메라·인식', 'CameraX, ML Kit Barcode·Text', 'Apache 2.0 / ML Kit 약관', 'QR·명판 인식', '설계'],
        ['저장·동기화', 'Room, WorkManager, Retrofit·OkHttp', 'Apache 2.0', '오프라인 저장, 재시도 업로드', '설계'],
        ['모델 실행', 'ONNX Runtime Android', 'MIT', '사전학습 음향 임베딩 실행', '설계'],
    ], [2.2, 5.6, 2.8, 4.6, 1.3], '표 7  현장 앱 기술 스택', size=7)
    figure(doc, FIG / 'fig4_app_flow.png', 17.0, '그림 4  현장 앱 화면(안드로이드 에뮬레이터, 화면 예시 데이터)')
    body2 = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(body2, 2)

    heading(doc, '4. 실험 결과')
    heading(doc, '4.1 실험 설정', 2)
    para(doc, f'실험 환경은 Intel Core Ultra 5 228V CPU, Python {R["environment"]["python"]}, PyTorch '
         f'{R["environment"]["torch"]}이다. 실행 시간은 공기압축기 실험 {R["runtime_s"]:.0f}초, 팬·기어박스 실험 '
         f'{DC["runtime_s"]:.0f}초이다. 공기압축기 시험 세트는 상태별 녹음 번호 순서상 마지막 15%이다(4.3절).', indent=True)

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
    para(doc, '모든 불량에서 정상과의 차이는 2~4 kHz에서 가장 컸고(5.9~11.6 dB), 차이의 '
         f'{pct(min(shares), 0)}~{pct(max(shares), 0)}가 200 Hz 이상에 있었다(그림 2, 표 3). 휴대폰 마이크의 약한 200 Hz 이하 '
         '응답[4]과 겹치지 않으므로 휴대폰 녹음과 스피커 재생 시연의 근거가 된다. 배포본은 약 4.7 kHz 이상 성분이 거의 없어 '
         '전처리에서 대역이 제한된 것으로 보인다.', indent=True)

    heading(doc, '4.3 녹음 순서 의존성 확인', 2)
    adj = R['S2_adjacency']
    ratios = [v['ratio'] for v in adj.values()]
    para(doc, '녹음 세션 정보가 없어, 같은 상태 안에서 번호가 이웃한 녹음 간 특징 거리를 무작위 쌍과 비교하였다. 비율은 '
         f'{min(ratios):.2f}~{max(ratios):.2f}로 이웃 녹음이 더 비슷해 연속 녹음 가능성이 있으므로, 녹음 번호 순서상 앞 85% 학습·'
         '마지막 15% 시험의 구간 분할을 주 평가로 쓴다.', indent=True)

    heading(doc, '4.4 원인 분류', 2)
    s3r = R['S3_random_split']
    table(doc, [
        ['분할', '모델', '정확도', 'macro-F1'],
        ['무작위', '로지스틱', pct(s3r['logistic']['accuracy']), f'{s3r["logistic"]["macro_f1"]:.3f}'],
        ['무작위', '랜덤 포레스트', pct(s3r['random_forest']['accuracy']), f'{s3r["random_forest"]["macro_f1"]:.3f}'],
        ['구간', '로지스틱', pct(s3b['logistic']['accuracy']), f'{s3b["logistic"]["macro_f1"]:.3f}'],
        ['구간', '랜덤 포레스트', pct(s3b['random_forest']['accuracy']), f'{s3b["random_forest"]["macro_f1"]:.3f}'],
    ], [1.4, 2.4, 1.8, 1.8], '표 4  공기압축기 원인 8종 분류(시험 272개)')
    para(doc, '구간 분할에서도 원인 8종을 거의 완벽하게 판별하여, 원인별 불량 소리가 확보된 3단계에서 같은 엔진으로 원인 판별이 '
         '가능함을 보였다.', indent=True)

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
    para(doc, '모든 기법이 AUC 0.999 이상이었다(표 5). 관리한계 기준 정상 오경보율은 T² 관리도 '
         f'{pct(t2r["normal"])}로, 대역별로 따로 한계를 검사하는 X̄-R 관리도({pct(xrr["normal"])})보다 낮았다. 그림 3과 같이 정상은 '
         'UCL 아래, 불량은 UCL 위에 모인다.', indent=True)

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
    para(doc, '프레임 T²는 로그 멜 연속 5프레임(320차원)의 프레임별 T²를 녹음 단위로 평균한 것이다. 기준 조건의 기준을 새 조건에 '
         f'그대로 쓰면 팬에서 정상의 {pct(fan_a["target_before"]["false_alarm"], 0)}가 이상으로 판정되었고, 새 조건 정상 10개로 '
         f'조건별 기준을 정하면 {pct(fan_a["target_registered"]["false_alarm"], 0)}가 되었다. 기어박스는 조건이 바뀌어도 오경보가 '
         f'늘지 않았다. 그러나 AUC는 {min(all_aucs):.2f}~{max(all_aucs):.2f}, T² 관리한계 기준 검출률은 '
         f'{pct(min(det_t2), 0)}~{pct(max(det_t2), 0)}였고 방법 간 우열은 기계마다 달랐다. 구간별 대역 에너지 X̄-R 관리도는 두 '
         f'기계 모두 기준 조건 정상의 {pct(min(DX[m]["methods"]["xbar_r"]["source"]["false_alarm"] for m in ("fan", "gearbox")), 0)}를 '
         '이상으로 판정하였다.', indent=True)

    heading(doc, '5. 고 찰')
    para(doc, '공기압축기는 단일 설비·단일 운전 조건이고 정상·불량 차이가 넓은 대역에 크게 나타나 성능이 높았다. 공장 소음이 섞인 '
         '팬·기어박스에서는 녹음 단위 로그 멜 통계와 프레임 특징 모두 구분이 어려웠다. 이에 따라 (1) 운전 조건·주변 소음이 '
         '바뀌면 기존 기준을 쓸 수 없으므로 등록 때 조건별 정상 녹음을 확보하고 조건 추가 시 기준을 재설정하며(정상 10개로 오경보 '
         '제거), (2) 소음이 큰 현장에는 사전학습 음향 임베딩처럼 소음에 강한 특징과 기계 가까이 지정한 녹음 위치가 필요하다.',
         indent=True)

    heading(doc, '6. 결론 및 향후 계획')
    para(doc, '정상 소리로 시작해 수리 피드백으로 원인 판별까지 확장하는 단계적 소리 진단 서비스를 설계하고, 공개 실측 데이터로 '
         '1단계 T² 관리도 이상 탐지(공기압축기 AUC 1.000)와 3단계 원인 판별(정확도 100%)이 같은 엔진에서 동작함을 확인하였다. '
         '공장 소음 데이터에서는 조건별 기준 등록으로 오경보를 제거했으나 탐지 성능이 낮아 소음에 강한 특징이 필요하다. 향후 '
         '(1) 사전학습 음향 임베딩 특징 비교, (2) 현장 앱의 녹음·휴대폰 내 판정·동기화 모듈 연결과 서비스 서버·관리자 웹 구현, '
         '(3) 스피커 재생 재녹음 실측 시험 세트와 실제 설비 녹음 검증, (4) 확신도 보정·판단 보류·미등록 유형 판별을 거쳐 실시간 '
         '시연 시스템을 완성한다.', indent=True)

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
        '[12] Google, "Android 15 Compatibility Definition Document," Sec. 5.4.2 Capture for Voice Recognition and '
        'Sec. 5.11 Capture for Unprocessed, 2024.',
    ]
    if not with_personal:
        refs = [r for r in refs if not r.startswith('[12]')]  # [12]는 개인 리포트에서만 인용
    for ref in refs:
        p = para(doc, ref, size=7.5, space_after=1)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = Pt(10)  # 맑은 고딕 기본 줄 높이가 커서 고정 줄 간격 사용

    if with_personal:
        personal_app_report(doc)

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(out)


try:  # 개인 리포트 장은 로컬에만 있다(sound/personal_report.py, 저장소 제외)
    from personal_report import personal_app_report
except ImportError:
    personal_app_report = None


if __name__ == '__main__':
    build()
    build(with_personal=False, out=OUT_COMMON)
