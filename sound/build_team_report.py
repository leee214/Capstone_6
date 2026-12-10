"""팀 공통 중간 보고서(Word, 1단 구성) 생성. 수치는 build_report와 같이 reports/b-sound/의 결과 JSON에서 읽는다.

출력: docs/report/중간_보고서_공통.docx
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_report import CANDS, DC, DX, FIG, R, ROOT, pct, set_cell_shading  # noqa: E402

OUT = ROOT / 'docs/report/중간_보고서_공통.docx'
OUT_FULL = ROOT / 'docs/report/중간_보고서_개인A포함.docx'  # 공통 + 개인 리포트(로컬 전용, 저장소 제외)
FONT = '맑은 고딕'
INK, NAVY, BLUE, GRAY = '252F3A', '1A3652', '245B81', '5A6774'
SYMBOL = re.compile('(X̄|R̄)')


def define_style(doc, name, size, bold=False, color=INK, before=0, after=5, line=1.2, base='Normal'):
    styles = doc.styles
    st = styles[name] if name in [s.name for s in styles] else styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    if name != 'Normal':
        st.base_style = styles[base]
    st.font.name = FONT
    st.font.size = Pt(size)
    st.font.bold = bold
    st.font.color.rgb = RGBColor.from_string(color)
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), FONT)
    pf = st.paragraph_format
    pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), line
    if name == 'Normal':  # 한글과 영문·숫자 사이 자동 간격("10 초")을 끈다. 다른 스타일은 Normal을 따른다
        ppr = st.element.get_or_add_pPr()
        spacing = ppr.find(qn('w:spacing'))
        for tag in ('w:autoSpaceDE', 'w:autoSpaceDN'):
            el = OxmlElement(tag)
            el.set(qn('w:val'), '0')
            spacing.addprevious(el)
    return st


def add_text(p, text, bold=False):
    """X̄·R̄ 결합 기호는 맑은 고딕에 없어서 Cambria Math로 따로 쓴다."""
    for piece in SYMBOL.split(text):
        if not piece:
            continue
        run = p.add_run(piece)
        run.bold = bold or None
        if SYMBOL.fullmatch(piece):
            run.font.name = 'Cambria Math'
            run._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), 'Cambria Math')
    return p


def para(doc, text='', style='Normal', align=None, lead=None):
    """lead: 문단 앞 굵은 소제목."""
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    if lead:
        add_text(p, lead + ' ', bold=True)
    if text:
        add_text(p, text)
    return p


def h1(doc, text):
    p = para(doc, text, 'H1')
    p.paragraph_format.keep_with_next = True
    return p


def h2(doc, text):
    p = para(doc, text, 'H2')
    p.paragraph_format.keep_with_next = True
    return p


def equation(doc, text):
    return para(doc, text, align=WD_ALIGN_PARAGRAPH.CENTER)


def caption(doc, text):
    return para(doc, text, 'CaptionCustom', WD_ALIGN_PARAGRAPH.CENTER)


def figure(doc, path, width_cm, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, text)


def figure_pair(doc, paths, width_cm, text):
    t = doc.add_table(rows=1, cols=len(paths))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, path in zip(t.rows[0].cells, paths):
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, text)


def table(doc, rows, widths_cm, title, header_rows=1, size=8):
    cap = caption(doc, title)
    cap.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Cm(widths_cm[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_text(p, str(value), bold=i < header_rows)
            for run in p.runs:
                run.font.size = Pt(size)
            if i < len(rows) - 1:
                p.paragraph_format.keep_with_next = True  # 표가 쪽에서 갈라지지 않게
            if i < header_rows:
                set_cell_shading(cell, 'E8EEF7')
        t.rows[i]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    spacer = para(doc)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = Pt(3)
    return t


def build(out=OUT, personal=None):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin, sec.bottom_margin = Cm(1.78), Cm(1.63)
    define_style(doc, 'Normal', 9, line=1.0)
    define_style(doc, 'ReportTitle', 17, True, NAVY, after=8, line=1.0)
    define_style(doc, 'ReportSubtitle', 9, False, GRAY, after=11, line=1.0)
    define_style(doc, 'H1', 13, True, NAVY, before=10, after=4, line=1.0)
    define_style(doc, 'H2', 10.5, True, BLUE, before=6, after=3, line=1.0)
    define_style(doc, 'CaptionCustom', 8, False, GRAY, before=3, after=6, line=1.0)
    define_style(doc, 'Small', 7.5, False, GRAY, after=1, line=1.0)

    s4, s3b, s3r = R['S4_anomaly'], R['S3_block_split'], R['S3_random_split']
    t2r, xrr = s4['mahalanobis_t2']['rule_flag_rate'], s4['xbar_r']['rule_flag_rate']
    n_norm = s4['test_counts']['normal']
    fan_a, gear_a = DC['fan']['A_clip_t2'], DC['gearbox']['A_clip_t2']
    all_aucs = [DC[m][k][d]['auc'] for m in ('fan', 'gearbox') for k in CANDS for d in ('source', 'target_registered')]
    bs_f, bs_g = DC['fan']['bootstrap']['diff_ci95']['B_clip_knn-A_clip_t2'], DC['gearbox']['bootstrap']['diff_ci95']['B_clip_knn-A_clip_t2']
    rs_f = DC['fan']['bootstrap']['rule_score']
    sel_text = ('엔진 후보는 결과를 보기 전에 정한 규칙(팬의 기준 AUC와 등록 후 새 조건 AUC의 평균)으로 비교하였다. 이 점수는 팬에서 '
                f'kNN {rs_f["B_clip_knn"]:.3f}, T² {rs_f["A_clip_t2"]:.3f}로 kNN이 높았으나 시험 녹음 부트스트랩(2,000회)으로 구한 '
                f'차이의 95% 구간이 {bs_f["lo"]:+.3f}~{bs_f["hi"]:+.3f}로 0을 포함하였고, 기어박스에서는 T²가 {-bs_g["diff"]:.3f} 높았다. '
                '두 후보를 구분할 근거가 없으므로 공기압축기에서 오경보가 적고 새 조건 등록이 μ·UCL 재설정만으로 끝나는 T² 관리도를 '
                '엔진으로 쓴다.')
    det_t2 = [v[d]['detection'] for v in (fan_a, gear_a) for d in ('source', 'target_registered')]
    acc_lr, acc_rf = pct(s3b['logistic']['accuracy']), pct(s3b['random_forest']['accuracy'])

    # 제목
    p = para(doc, style='ReportTitle')
    p.add_run('휴대폰 녹음 기반 설비 소리 진단 시스템의')
    p.add_run().add_break()
    p.add_run('개발 및 소음 강건성 연구')
    para(doc, '테크니컬 리포트  |  Smartphone-Based Acoustic Fault Diagnosis for Industrial Equipment', 'ReportSubtitle')
    para(doc, '서강대학교 컴퓨터공학과  /  6팀', lead=None).runs[0].bold = True
    para(doc, '이승현 · 전민재 · 채동혁 · 남관우   |   2026. 10.')

    h1(doc, '요약 (Abstract)')
    para(doc, '중소 제조 현장은 설비 상태를 숙련자의 청각과 정기 순회 점검으로 파악한다. 본 연구는 상시 감시 센서 없이 휴대폰으로 '
         '설비 작동음을 10초 녹음하고 설비별 정상 소리 기준과 비교해 이상을 탐지하는 1:1 맞춤형 진단 서비스를 제안한다. 등록 '
         '직후에는 정상 소리만으로 정상·이상 판정과 추세를 제공하고, 수리 피드백으로 원인별 불량 소리가 모이면 원인 분류기를 '
         '학습·검증해 단계적으로 적용한다.')
    para(doc, '진단 엔진은 STFT 기반 로그 멜 특징, Hotelling T² 관리도 기반 설비별 정상 기준 이상 탐지, 원인 분류기로 구성된다. '
         '공기압축기 실측 데이터(정상 + 불량 7종, 1,800개)의 녹음 번호 구간 분할 시험에서 원인 8종 분류 정확도 '
         f'{acc_rf}(랜덤 포레스트)·{acc_lr}(로지스틱 회귀), 이상 탐지 AUC {s4["mahalanobis_t2"]["auc_all"]:.3f}, 관리한계 기준 '
         f'정상 오경보율 {pct(t2r["normal"])}(X̄-R 관리도 {pct(xrr["normal"])})를 얻었다. 공장 소음이 섞인 DCASE 2025 '
         f'팬·기어박스에서는 새 운전 조건의 정상 녹음 10개로 기준을 다시 정해 팬 오경보율을 '
         f'{pct(fan_a["target_before"]["false_alarm"], 0)}에서 {pct(fan_a["target_registered"]["false_alarm"], 0)}로 줄였으나 '
         f'AUC는 {min(all_aucs):.2f}~{max(all_aucs):.2f}에 그쳤다. 이를 개선하기 위해 실제 소음 증강 학습과 GAN 기반 작동음 '
         '복원을 비교하는 소음 강건성 연구를 설계하였다. 모든 수치는 공개 실측 데이터의 결과이며 휴대폰·실제 공장 현장 검증은 '
         '포함하지 않는다.')

    h1(doc, '1. 서론')
    h2(doc, '1.1 연구 배경')
    para(doc, '베어링 손상, 밸브 누설, 회전체 불균형, 마찰·충격 같은 설비 불량은 운전음의 주파수 분포와 시간 패턴을 바꾼다. '
         '숙련자의 청각 판단은 기준이 사람마다 다르고 기록이 남지 않으며, 진동 센서 기반 상시 감시는 설비마다 설치·관리 비용이 '
         '들어 중소 공장은 정기 순회 점검에 의존한다. 스마트폰은 마이크와 통신 기능을 갖추고 있어 순회 점검을 보조하는 도구로 '
         '쓸 수 있다.')
    para(doc, '그러나 휴대폰 마이크의 주파수 응답, 녹음 거리, 부하·회전 속도, 주변 설비 소음 때문에 하나의 정상 기준을 모든 '
         '설비와 환경에 적용하기 어렵다. 따라서 본 연구는 설비마다 정상 기준을 등록하고 운전 조건이 바뀌면 기준을 다시 정하는 '
         '구조를 택한다.')
    h2(doc, '1.2 연구 목적 및 범위')
    para(doc, '본 연구의 목표는 ① 휴대폰 녹음의 전처리와 푸리에 변환 기반 특징 추출, ② 정상 소리 기반 설비별 이상 탐지, '
         '③ 수리 피드백 기반 단계적 원인 분류, ④ 실제 소음 증강과 GAN 복원을 통한 소음 강건성 개선, ⑤ 현장 앱·서버 통합이다. '
         '진단 엔진은 단일 운전 조건의 공기압축기 데이터로 원인 분류와 이상 탐지를 검증하고, 공장 소음이 섞이고 운전 조건이 '
         '바뀌는 DCASE 2025 팬·기어박스 데이터로 소음·조건 변화에서의 이상 탐지를 검증한다.')

    h1(doc, '2. 관련 연구 및 기술적 배경')
    h2(doc, '2.1 설비별 음향 진단 접근')
    para(doc, 'Verma 등은 공기압축기 정상과 불량 7종 소리를 공개하고 이를 이용한 상태 분류를 제안하였으며[1], 공기압축기 소리를 '
         '인식하는 Android 앱으로 94.75% 이상의 분류 정확도를 보고하였다[2]. ABB 연구진은 200 Hz 이하 응답이 약한 휴대폰 '
         '마이크로도 신호 처리로 베어링 결함을 검출하였고[3, 4], Siegel 등은 스마트폰으로 녹음한 엔진 소리에 푸리에·웨이블릿·'
         'MFCC 특징과 선형 SVM을 적용해 실화를 99% 이상 검출하였다[5]. 특허로는 정상 상태 녹음 대비 부분 조립품별 고장 가능성'
         '(0~100)을 표시하고 기술자 수정값을 학습하는 방법[6], 펌프 소리를 기종별 소리 패턴과 비교해 베어링 손상·캐비테이션·'
         '건운전·불균형을 인식하는 방법[7]이 있다.')
    para(doc, 'DCASE Task 2는 고장 데이터가 희소한 환경에서 정상 소리만으로 이상을 검출하는 문제를 운전 조건·소음 변화와 적은 '
         '정상 녹음 조건에서 평가한다[8]. 기존 방법은 미리 학습한 분류기로 정해진 고장을 판별하거나[2, 5] 제조사의 기종별 소리 '
         '패턴이 필요하다[7]. 본 연구는 설비마다 정상 소리만으로 관리한계를 만들어 등록 직후부터 이상을 판정하고, 정비 기록으로 '
         '원인 정답이 확보된 뒤 원인 분류로 확장한다.')
    h2(doc, '2.2 신호 처리 및 통계적 판정')
    para(doc, '기계음은 여러 주파수 성분이 겹친 신호이므로 단시간 푸리에 변환(STFT)으로 시간에 따른 스펙트럼을 구한다. 창 길이 N, '
         '이동 간격 H, 창 함수 w[n]에 대해 다음과 같다.')
    equation(doc, 'X[m, k] = Σₙ x[n + mH] · w[n] · e^(−j2πkn/N)')
    para(doc, '상태별 평균 스펙트럼은 Welch 방법[9]으로 추정한다. 정상 기준 이상 탐지에는 다변량 관리도인 Hotelling T²[10]를 쓴다.')
    equation(doc, 'T²(x) = (x − μ)ᵀ Σ⁻¹ (x − μ)')
    para(doc, 'μ와 Σ는 정상 학습 특징의 평균과 공분산이다. 특징 차원에 비해 녹음 수가 적으면 Σ의 역행렬이 불안정하므로 '
         'Ledoit-Wolf 축소 추정[11]으로 안정화한다. T² 관리도는 특징마다 따로 한계를 두는 X̄-R 관리도[10]의 다변량 확장으로, '
         '특징 간 상관을 반영한다.')
    h2(doc, '2.3 적용 범위와 서비스 원칙')
    para(doc, '한 설비에서 높은 정확도를 보여도 다른 제조사·부하·녹음 위치로 일반화되지 않는다. 따라서 설비별 기준을 유지하고, '
         '원인 분류는 고장 정답이 축적된 설비에만 제공한다. 모델이 예측한 원인과 정비로 확인된 실제 원인은 분리해 기록하여 이후 '
         '모델 검증에 쓴다.')

    h1(doc, '3. 시스템 구성 및 처리 흐름')
    para(doc, '서비스는 그림 1의 7단계로 운영되며 제공 범위는 데이터에 따라 확장된다. 1단계(등록 직후)는 정상 기준으로 정상·이상 '
         '판정, 변화 주파수 대역, 기본 점검 항목, 추세를 제공하고, 2단계(운영 중)는 수리마다 실제 원인과 수리 전후 녹음을 원인 '
         '정답으로 축적한다. 3단계는 원인별 녹음 수·운전 조건 범위 기준을 채우면 원인 분류기를 자동 학습하고 녹음 순서 기준 '
         '검증을 통과하면 적용한다.')
    figure(doc, FIG / 'fig1_service_flow.png', 11.0, '그림 1. 설비 등록부터 정상 기준 구축·순회 점검·수리 피드백까지의 서비스 흐름과 진단 엔진')

    h2(doc, '3.1 데이터')
    table(doc, [
        ['구분', '공기압축기[1]', '팬·기어박스(DCASE 2025 Task 2)[8]'],
        ['검증 대상', '원인 분류, 이상 탐지(1·3단계)', '공장 소음·운전 조건 변화 속 이상 탐지(1단계)'],
        ['상태', '정상 + 불량 7종', '정상 + 이상(종류 미표시)'],
        ['규모', '상태당 225개, 총 1,800개', '기계당 학습 정상 1,000개, 시험 200개'],
        ['운전 조건', '단일', '기준 조건 + 새 조건'],
        ['신호', '16 kHz, 모노, 3.125초', '16 kHz, 모노, 10초'],
        ['라이선스', '인용·저작권 고지 조건 허용', 'CC BY-NC-SA 4.0(비상업)'],
    ], [2.6, 6.0, 7.4], '표 1. 사용 데이터')
    para(doc, '공기압축기 불량은 흡입 밸브 누설(LIV), 토출 밸브 누설(LOV), 역지 밸브(NRV), 피스톤 링, 플라이휠, 라이더 벨트, '
         '베어링이다. 팬·기어박스는 기계당 한 대를 녹음하고 같은 기계를 손상시켜 이상 소리를 얻었으며, 실제 공장 소음이 섞여 '
         '제공된다. 학습용은 기준 조건 정상 990개와 새 조건 정상 10개, 시험용은 조건별 정상 50개·이상 50개이다. 조건 차이는 팬이 '
         '섞인 소음 종류(기준 3종, 새 2종), 기어박스가 운전 속성(기준 6종, 새 3종)이다. 모든 데이터는 공식 배포본의 크기·해시를 '
         '확인하였다.')

    h2(doc, '3.2 전처리 및 특징 추출')
    para(doc, '두 데이터는 16 kHz·모노·16비트 WAV로 배포되어 리샘플링 없이 −1~1 범위로 변환해 쓰며, 원음의 음량과 결함 성분을 '
         '유지하기 위해 음량 정규화와 잡음 제거는 하지 않는다. 녹음마다 N = 1024(64 ms), 50% 겹침, Hann 창으로 STFT를 계산하고, '
         '파워 스펙트럼 |X|²에 64개 삼각형 멜 필터와 로그를 적용한다. 멜 대역별 시간 평균·표준편차(128차원)와 로그 RMS를 이어 '
         '129차원 녹음 특징을 만든다(주파수 해상도 fs/N ≈ 15.6 Hz). 현장 앱은 녹음을 16 kHz로 변환하고 길이·크기·클리핑·무음 '
         '검사를 통과한 녹음만 같은 경로로 판정하도록 설계하였다.')

    h2(doc, '3.3 이상 탐지와 원인 분류')
    para(doc, '이상 탐지는 정상 학습 녹음의 μ, Σ로 T²를 계산해 검증 정상 T²의 99번째 백분위수(UCL)를 넘으면 이상으로 판정하고, '
         '점검별 T²를 이어 추세를 만든다. 운전 조건·주변 소음이 바뀌면 그 조건의 정상 녹음으로 μ와 UCL만 다시 정하고 Σ는 '
         '공유한다(조건별 기준). 새 조건 UCL은 각 등록 녹음을 나머지 등록 녹음의 평균으로 평가한 T²의 최댓값이다. 원인 분류는 '
         '랜덤 포레스트를 로지스틱 회귀와, 이상 탐지는 구간별 대역 에너지 X̄-R 관리도, PCA(분산 95%)·오토인코더'
         '(129-64-16-64-129) 복원 오차, k-최근접 이웃 거리와 비교한다(표 2).')
    table(doc, [
        ['구분', '이상 탐지(1단계)', '원인 분류(3단계)'],
        ['모델', 'Hotelling T² 관리도', '랜덤 포레스트'],
        ['학습 데이터', '정상 소리만', '원인 정답이 달린 정상·불량 소리'],
        ['전처리', '정상 학습분의 평균·표준편차로 표준화', '없음(트리 모델)'],
        ['학습', 'μ, Σ 추정(Ledoit-Wolf), 반복 학습 없음', '결정 트리 300그루, 깊이 제한 없음'],
        ['판정', 'T² > UCL(검증 정상 T²의 99번째 백분위수)', '트리 투표 비율이 가장 높은 원인'],
        ['조건 추가', '새 조건 정상 녹음으로 μ, UCL 재설정', '조건 범위 기준 충족 시 재학습'],
        ['비교 모델', 'X̄-R, PCA, 오토인코더, kNN', '로지스틱 회귀(표준화, L2)'],
    ], [2.6, 7.0, 6.4], '표 2. 모델과 학습 설정')
    para(doc, '공기압축기는 상태별 녹음 번호 순서로 학습 70%·검증 15%·시험 15%로 나눈다. 이상 탐지는 학습 정상으로 기준, 검증 '
         '정상으로 UCL을 정하고, 원인 분류는 학습·검증(85%)으로 학습한다. 팬·기어박스는 기준 조건 정상 990개 중 번호를 11로 나눈 '
         '나머지가 10인 90개로 UCL, 나머지 900개로 기준을 만들고, 새 조건은 정상 10개로 등록한다. 시험 녹음은 학습·관리한계 '
         '설정에 쓰지 않는다. 오토인코더는 Adam(학습률 10⁻³)으로 300회 학습하였다.', lead='데이터 분할.')
    para(doc, 'T² 관리도는 정상 소리만으로 등록 직후 쓸 수 있고, 반복 학습 없이 평균·공분산만 추정하며, 관리한계 초과 여부로 '
         '판정 근거를 설명할 수 있다. 랜덤 포레스트는 원인별 녹음이 적고(공기압축기 원인당 225개) 입력이 129차원 벡터인 조건에서 '
         '하이퍼파라미터 조정 없이 CPU로 빠르게 재학습할 수 있고, 원인별 투표 비율을 확신도·판단 보류의 근거로 쓴다.',
         lead='모델 선택 근거.')

    h2(doc, '3.4 소음 증강 및 GAN 기반 복원 연구')
    para(doc, '현장 녹음에는 대상 설비음에 절삭기·송풍기·드릴·타격음 같은 주변 소음이 더해진다. 소음 강건성 연구는 설비 원음에 '
         '실제로 녹음한 배경 소음을 목표 SNR로 더해 진단기를 학습하는 소음 증강과, 소음이 섞인 소리에서 설비 작동음을 복원하는 '
         'GAN을 분리해 평가하도록 설계하였다. 혼합음은 y = s + αn이며, α는 원음 s와 소음 n의 에너지 비가 목표 SNR이 되도록 '
         '정한다.')
    equation(doc, 'SNR = 10 · log₁₀ ( Σ s² / Σ (αn)² )  [dB]')
    para(doc, '복원 모델은 혼합음을 입력받아 작동음을 출력하는 생성기와, 원음과 복원음을 구분하는 판별기를 적대적으로 학습하며[12], '
         '기어 음향 진단에서처럼 진단기 앞단의 잡음 제거 단계로 둔다[13]. GAN은 새로운 결함 소리를 만드는 장치가 아니라 고장 '
         '관련 음향 단서를 보존하는 복원 모듈이다. 배경 소음 녹음은 학습용과 시험용을 나누어 같은 소음이 학습과 시험에 함께 '
         '쓰이지 않게 한다.')
    para(doc, '비교 경로는 (A) 혼합음 → 기준 진단기, (B) 혼합음 → 소음 증강 진단기, (C) GAN 복원음 → B와 같은 진단기이다. A와 B의 '
         '차이는 증강 학습의 효과, B와 C의 차이는 복원 단계의 추가 효과를 나타낸다. SNR 20·10 dB는 학습 조건, 0 dB는 강한 외부 '
         '간섭에 대한 시험 조건으로 둔다.')
    figure(doc, FIG / 'fig7_noise_restoration.png', 12.5, '그림 2. 소음 증강 학습과 GAN 복원 전·후의 같은 진단기 비교 구조')

    h2(doc, '3.5 평가 기준')
    para(doc, '이상 탐지는 AUC와 관리한계 기준 결함 검출률·정상 오경보율로, 원인 분류는 정확도와 macro-F1로 평가한다. 운전 조건 '
         '변화는 새 조건 정상 녹음의 등록 전후 오경보율로 평가한다. 복원 파형은 SI-SDR 개선량[14], STFT 거리, RMS 오차, 대역별 '
         '에너지 변화를 함께 기록한다. 복원 후 평균 음질이 좋아져도 특정 결함의 약한 주파수 성분이 사라져 검출률이 떨어지면 '
         '강건성 향상으로 보지 않는다.')

    h1(doc, '4. 실험 결과')
    h2(doc, '4.1 실험 설정')
    para(doc, f'실험 환경은 Intel Core Ultra 5 228V CPU, Python {R["environment"]["python"]}, PyTorch '
         f'{R["environment"]["torch"]}이다. 실행 시간은 공기압축기 실험 {R["runtime_s"]:.0f}초, 팬·기어박스 실험 '
         f'{DC["runtime_s"]:.0f}초이다.')

    h2(doc, '4.2 공기압축기')
    d = R['S1_spectrum']['mean_abs_db_diff_vs_healthy']
    shares = [v['share_above_200Hz'] for v in d.values()]
    para(doc, '모든 불량에서 정상과의 평균 스펙트럼 차이는 2~4 kHz에서 가장 컸고(5.9~11.6 dB), 차이의 '
         f'{pct(min(shares), 0)}~{pct(max(shares), 0)}가 200 Hz 이상에 있었다(그림 3 왼쪽). 휴대폰 마이크의 약한 200 Hz '
         '이하 응답[3]과 겹치지 않으므로 휴대폰 녹음으로 구분할 수 있는 대역이다. 배포본은 약 4.7 kHz 이상 성분이 거의 없어 '
         '전처리에서 대역이 제한된 것으로 보인다.', lead='상태별 소리 지문.')
    figure_pair(doc, [FIG / 'fig2_psd.png', FIG / 'fig3_t2_chart.png'], 7.2,
                '그림 3. 상태별 평균 파워 스펙트럼 밀도(왼쪽)와 Hotelling T² 관리도(오른쪽, 시험 녹음 중 정상 20개·불량 20개 표시)')
    ratios = [v['ratio'] for v in R['S2_adjacency'].values()]
    para(doc, '녹음 세션 정보가 없어, 같은 상태 안에서 번호가 이웃한 녹음 간 특징 거리를 무작위 쌍과 비교하였다. 비율이 '
         f'{min(ratios):.2f}~{max(ratios):.2f}로 이웃 녹음이 더 비슷해 연속 녹음일 가능성이 있으므로, 무작위 분할 대신 녹음 번호 '
         '구간 분할을 주 평가로 쓴다.', lead='녹음 순서 의존성.')
    para(doc, f'원인 8종 분류 정확도(시험 272개)는 구간 분할에서 로지스틱 회귀 {acc_lr}(macro-F1 '
         f'{s3b["logistic"]["macro_f1"]:.3f}), 랜덤 포레스트 {acc_rf}({s3b["random_forest"]["macro_f1"]:.3f}), 무작위 분할에서 '
         f'각각 {pct(s3r["logistic"]["accuracy"])}({s3r["logistic"]["macro_f1"]:.3f}), '
         f'{pct(s3r["random_forest"]["accuracy"])}({s3r["random_forest"]["macro_f1"]:.3f})였다. 원인별 불량 소리가 확보된 '
         '3단계에서 같은 특징으로 원인 판별이 가능함을 보인다.', lead='원인 분류.')
    table(doc, [
        ['방법', 'AUC', '정상 오경보율', '불량 검출률'],
        ['T² 관리도(제안)', f'{s4["mahalanobis_t2"]["auc_all"]:.3f}', pct(t2r['normal']), pct(t2r['fault'], 0)],
        ['X̄-R 관리도', f'{s4["xbar_r"]["auc_all"]:.3f}', pct(xrr['normal']), pct(xrr['fault'], 0)],
        ['PCA 복원 오차', f'{s4["pca"]["auc_all"]:.3f}', '-', '-'],
        ['오토인코더', f'{s4["autoencoder"]["auc_all"]:.3f}', '-', '-'],
    ], [4.0, 2.6, 3.2, 3.2], f'표 3. 공기압축기 이상 탐지(시험: 정상 {n_norm}개, 불량 {s4["test_counts"]["fault"]}개)')
    para(doc, '모든 기법이 AUC 0.999 이상이었다. 관리한계 기준 정상 오경보율은 T² 관리도 '
         f'{pct(t2r["normal"])}(정상 {n_norm}개 중 {round(t2r["normal"] * n_norm)}개)로, 대역마다 따로 한계를 검사하는 X̄-R '
         f'관리도({pct(xrr["normal"])})보다 낮았고 불량은 모두 검출하였다(표 3, 그림 3 오른쪽).', lead='이상 탐지.')

    h2(doc, '4.3 팬·기어박스(공장 소음·운전 조건 변화)')
    names6 = dict(A_clip_t2='T²(제안)', B_clip_knn='kNN', C_frame_t2='프레임 T²')
    rows = [['기계', '방법', 'AUC(기준 / 새)', '새 조건 오경보(등록 전 → 후)', '검출률(기준 / 새)']]
    for m, mk in (('fan', '팬'), ('gearbox', '기어박스')):
        for k in CANDS:
            v = DC[m][k]
            rows.append([mk, names6[k], f'{v["source"]["auc"]:.2f} / {v["target_registered"]["auc"]:.2f}',
                         f'{pct(v["target_before"]["false_alarm"], 0)} → {pct(v["target_registered"]["false_alarm"], 0)}',
                         f'{pct(v["source"]["detection"], 0)} / {pct(v["target_registered"]["detection"], 0)}'])
    table(doc, rows, [2.0, 2.6, 3.4, 4.6, 3.4], '표 4. 팬·기어박스 이상 탐지(조건별 시험: 정상 50개, 이상 50개)')
    xr_fa = min(DX[m]['methods']['xbar_r']['source']['false_alarm'] for m in ('fan', 'gearbox'))
    para(doc, '프레임 T²는 로그 멜 연속 5프레임(320차원)의 프레임별 T²를 녹음 단위로 평균한 것이다. 기준 조건의 기준을 새 조건에 '
         f'그대로 쓰면 팬에서 정상의 {pct(fan_a["target_before"]["false_alarm"], 0)}가 이상으로 판정되었고, 새 조건 정상 10개로 '
         f'조건별 기준을 정하면 {pct(fan_a["target_registered"]["false_alarm"], 0)}가 되었다. 기어박스는 조건이 바뀌어도 오경보가 '
         f'늘지 않았다. 그러나 AUC는 {min(all_aucs):.2f}~{max(all_aucs):.2f}, T² 관리한계 기준 검출률은 '
         f'{pct(min(det_t2), 0)}~{pct(max(det_t2), 0)}였다. 구간별 대역 에너지 X̄-R 관리도는 두 '
         f'기계 모두 기준 조건 정상의 {pct(xr_fa, 0)}를 이상으로 판정하였다. ' + sel_text)

    h1(doc, '5. 중간 연구 고찰 및 향후 계획')
    h2(doc, '5.1 중간 연구 성과 및 앱 개발 현황')
    para(doc, f'공기압축기에서 같은 특징으로 1단계 이상 탐지(AUC {s4["mahalanobis_t2"]["auc_all"]:.3f}, 정상 오경보율 '
         f'{pct(t2r["normal"])})와 3단계 원인 분류(정확도 {acc_rf}~{acc_lr})가 동작함을 확인하였고, 팬·기어박스에서는 조건별 기준 '
         '등록으로 새 운전 조건의 오경보를 제거하였다. 현장 앱은 안드로이드 네이티브(Kotlin, Jetpack Compose)로 화면 19종을 구현하였고, 설비 3D 모델과 녹음 지점은 '
         'SceneView(Filament)로 표시한다(그림 4). 특징 추출·T² 계산은 앱에서 수행해 통신 없이 판정하고, 서버와는 점검 결과 '
         '업로드와 설비별 정상 기준(μ, Σ⁻¹, UCL) 내려받기로만 통신하도록 설계하였다. 화면은 예시 데이터로 동작하며 녹음·휴대폰 '
         '내 판정·동기화 모듈은 설계 단계이다.')
    figure(doc, FIG / 'fig4_app_flow.png', 11.5, '그림 4. 현장 앱 화면(안드로이드 에뮬레이터, 예시 데이터): 순회 점검 목록·3D 녹음 위치·위치 맞추기·녹음·판정 결과')

    h2(doc, '5.2 연구의 한계 및 기술적 고찰')
    para(doc, '공기압축기는 단일 설비·단일 운전 조건이고 정상·불량 차이가 넓은 대역에 크게 나타나 성능이 높았다. 시험 정상 녹음이 '
         f'{n_norm}개뿐이며 다른 기종·운전 조건으로 일반화할 수 없다. 공장 소음이 섞인 팬·기어박스에서는 녹음 단위 로그 멜 통계와 '
         '프레임 특징 모두 정상과 이상을 잘 구분하지 못했다. 따라서 (1) 운전 조건·주변 소음이 바뀌면 기존 기준을 쓸 수 없으므로 '
         '등록 때 조건별 정상 녹음을 확보하고 조건이 추가되면 기준을 다시 정해야 하며, (2) 소음이 큰 현장에서는 소음에 강한 특징 '
         '또는 소음 영향을 줄이는 전처리가 필요하다. 3.4절의 소음 증강·GAN 복원 연구가 이 문제를 다룬다. 다만 복원 과정에서 고장 '
         '관련 주파수·충격 성분이 손실되면 오히려 고장 누락이 늘 수 있으므로, 복원 전후의 결함 검출률과 정상 오경보율을 같은 '
         '시험 자료에서 비교해야 한다.')
    para(doc, '실제 현장에서는 마이크 응답, 녹음 거리·방향, 잔향이 함께 바뀌므로 휴대폰 녹음 검증이 필요하다. 서비스에서는 설비 ID, '
         '운전 조건, 녹음 위치, 모델 버전과 정상 기준을 함께 관리해 서로 다른 조건의 결과가 섞이지 않게 한다.')

    h2(doc, '5.3 향후 연구 계획')
    para(doc, '(1) 실제 배경 소음의 SNR별 혼합 자료를 확정하고, 소음 증강 진단기와 GAN 복원 결합 진단기를 같은 데이터 분할·판정 '
         '기준에서 비교한다. (2) 사전학습 음향 임베딩 특징을 T² 관리도·조건별 기준에 넣어 로그 멜 특징과 비교한다. (3) 현장 앱의 '
         '녹음·품질 검사·휴대폰 내 판정·동기화 모듈을 서비스 서버·관리자 웹과 연결한다. (4) 스피커 재생 재녹음 시험 세트와 실제 '
         '설비 녹음으로 운전 조건·마이크 위치·주변 소음을 기록하며 결함 검출률과 정상 오경보율을 측정한다. (5) 확신도 보정·판단 '
         '보류·미등록 유형 판별을 추가하고, 원인 분류의 다른 설비 적용은 독립 실측 검증 후 추진한다.')

    h1(doc, '참고문헌')
    refs = [
        '[1] N. K. Verma, R. K. Sevakula, S. Dixit, and A. Salour, "Intelligent condition based monitoring using acoustic '
        'signals for air compressors," IEEE Trans. Reliability, vol. 65, no. 1, pp. 291–309, 2016.',
        '[2] N. K. Verma, R. K. Sevakula, J. K. Gupta, S. Singh, S. Dixit, and A. Salour, "Smartphone application for fault '
        'recognition," Int. J. Smart Sensing and Intelligent Systems, vol. 6, no. 4, pp. 1763–1782, 2013.',
        '[3] M. Orman, P. Rzeszucinski, A. Tkaczyk, K. Krishnamoorthi, C. T. Pinto, and M. Sulowicz, "Bearing fault detection '
        'with the use of acoustic signals recorded by a hand-held mobile phone," Proc. CATCON, pp. 252–256, 2015.',
        '[4] P. Rzeszucinski, M. Orman, C. T. Pinto, A. Tkaczyk, and M. Sulowicz, "Bearing health diagnosed with a mobile '
        'phone," IEEE Industry Applications Magazine, vol. 24, no. 4, pp. 17–23, 2018.',
        '[5] J. E. Siegel, S. Kumar, I. Ehrenberg, and S. Sarma, "Engine misfire detection with pervasive mobile audio," '
        'Proc. ECML PKDD, LNCS, pp. 226–241, 2016.',
        '[6] B. Pal (Prophecy Sensors LLC), "Machine fault detection based on a combination of sound capture and on spot '
        'feedback," US Patent Application US20170178311A1, 2017.',
        '[7] F. Munk, C. L. Mogensen, and J. C. Aarestrup (Grundfos Holding A/S), "Method and system for detection of faults '
        'in pump assembly via handheld communication device," US Patent 10,316,849 B2, 2019.',
        '[8] T. Nishida, N. Harada, D. Niizumi, D. Albertini, R. Sannino, S. Pradolini, F. Augusti, K. Imoto, K. Dohi, '
        'H. Purohit, T. Endo, and Y. Kawaguchi, "Description and discussion on DCASE 2025 challenge task 2: First-shot '
        'unsupervised anomalous sound detection for machine condition monitoring," arXiv:2506.10097, 2025.',
        '[9] P. Welch, "The use of fast Fourier transform for the estimation of power spectra," IEEE Trans. Audio '
        'Electroacoustics, vol. 15, no. 2, pp. 70–73, 1967.',
        '[10] D. C. Montgomery, Introduction to Statistical Quality Control, Wiley.',
        '[11] O. Ledoit and M. Wolf, "A well-conditioned estimator for large-dimensional covariance matrices," J. '
        'Multivariate Analysis, vol. 88, no. 2, pp. 365–411, 2004.',
        '[12] S. Pascual, A. Bonafonte, and J. Serrà, "SEGAN: Speech enhancement generative adversarial network," Proc. '
        'Interspeech, pp. 3642–3646, 2017.',
        '[13] Z. E, X. Ma, Y. Yao, and L. Sun, "A recursive generative adversarial denoising learning method for '
        'acoustic-based gear fault diagnosis under non-stationary noise interference," Acoustics, vol. 7, no. 4, art. 76, 2025.',
        '[14] J. Le Roux, S. Wisdom, H. Erdogan, and J. R. Hershey, "SDR – half-baked or well done?," Proc. IEEE ICASSP, '
        'pp. 626–630, 2019.',
    ]
    for ref in refs:
        p = para(doc, ref, 'Small')
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.first_line_indent = Cm(-0.6)  # 번호 뒤 줄을 들여 써서 항목이 구분되게

    if personal:
        personal(doc)

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(out)


if __name__ == '__main__':
    build()
    try:  # 개인 리포트 장은 로컬에만 있다(sound/personal_report.py, 저장소 제외)
        from personal_report import personal_app_report
    except ImportError:
        personal_app_report = None
    if personal_app_report:
        build(OUT_FULL, personal_app_report)  # 공통 부분은 위 공통본과 같고, 개인 장만 뒤에 붙는다
