# 정상·이상 소리 공개 데이터 전면 조사

조사일: 2026-10-24 (Asia/Seoul)

## 1. 조사 목적과 확인 수준

사용자 요청에 따라 용접·특정 제조사·기존 CAXTON 설계에 한정하지 않고, **휴대폰으로 소리를 녹음해 정상/이상을 판정하는 시스템**에 사용할 공개 데이터를 조사했다. 사람의 말소리보다 기계·공정의 운전음이 대상이다.

AI Hub, Hugging Face, Zenodo, Mendeley Data, Kaggle, 연구기관·저자 저장소, DCASE 2020~2026을 검색했다. 아래 목록은 이번 조사에서 찾은 후보와 제외 사유를 함께 남긴 것이다. 원본과 재구성본·미러가 겹치므로 행 수를 독립 데이터셋 수로 해석하지 않는다.

- 확인한 것: 제공자 설명, 논문, 정상/이상 라벨 의미, 공개 경로, 표시된 파일 형식·규모·이용 조건. 일부는 저장소 API의 파일 목록·바이트 수·라이선스도 대조했다.
- **미실시**: 대용량 원본 다운로드, 전체 파일 무결성·라벨 검수, 청취, 모델 학습, 성능 평가, 실제 휴대폰 전이 평가.
- 표의 수치는 **제공자 보고값**이다. 직접 측정한 실험 결과가 아니다. 미확인 규모는 추정해서 채우지 않았다.
- 추천도는 이 프로젝트에 대한 조사자의 판단이다. 실제 성능을 뜻하지 않는다.
- 이번 변경은 대체 주제의 데이터 조사다. 기존 CAXTON 실험계획·성공 기준·고정 분할을 변경하지 않는다.

## 2. 먼저 검토할 후보

| 목적 | 우선 후보 | 선택 이유 | 첫 검수에서 해결할 점 |
|---|---|---|---|
| 산업공정 + 휴대폰 녹음 | SSCC | 실제 체인 컨베이어, 두 스마트폰과 전용 녹음기, 정상/고장 라벨 | 원본 세션과 동시 녹음 채널을 같은 분할에 묶을 수 있는지 |
| 쉽게 이해되는 실물 시연 + 휴대폰 차이 | Multi-Session Multi-Device Tool Degradation | 청소기·집진기·샌더, 여러 스마트폰, 단계별 열화 및 일부 정상/고장 라벨 | 작업별 이진 라벨 정의, 원본 기기·세션별 분할 |
| 여러 종류의 모터 고장 | IM-VACD | 아이폰·갤럭시로 직접 수집, 정상과 여러 고장 상태 | 모터 개체와 고장 라벨의 혼동, 실제 파일의 샘플레이트 |
| 논문과 비교할 표준 벤치마크 | DCASE 2020 또는 2023 Task 2 | 공식 기준선·정답·평가 도구 | 정상만 쓰는 학습 규칙과 별도 지도학습 실험 구분 |
| 공장 현장에서 발생한 이상음 | Air Compressor AAD | 실제 산업환경의 정상/이상 WAV, 별도 음원 합성 혼합을 피했다고 명시 | 긴 녹음의 세션 독립성, 이상 종류와 파일 ID 대응 |

위 추천의 근거는 각각 [SSCC 공식 페이지](https://yucongzh.github.io/SSCC-Dataset/), [공구 데이터 논문](https://pmc.ncbi.nlm.nih.gov/articles/PMC13264106/), [IM-VACD 원본](https://data.mendeley.com/datasets/yc8yhg5xjd/1), [DCASE 2023 공식 설명](https://dcase.community/challenge2023/task-first-shot-unsupervised-anomalous-sound-detection-for-machine-condition-monitoring), [압축기 원본](https://zenodo.org/records/12685116)이다.

## 3. 스마트폰으로 실제 수집한 후보

일반 마이크 실측보다 휴대폰 입력과 가까운 자료다. 외부 청진기·진동계 파형은 휴대폰 내장 마이크 소리와 구분한다.

| ID / 데이터·원본 링크 | 정상·이상 내용 | 음원·규모 | 이용 조건 / 프로젝트 적합성 |
|---|---|---|---|
| A01 [SSCC: Single-Speed Chain Conveyor](https://yucongzh.github.io/SSCC-Dataset/) | 정상 + 4가지 고장, 속도·하중·배경소음 조건 | 6,669개 5초 클립. Zoom H5 44.1 kHz, iPhone 11 44.1 kHz, Xiaomi Mi 9 SE 48 kHz. 음향 3개 + 진동 4개 채널 | CC BY 4.0. **최우선**. 같은 시점의 여러 채널은 독립 표본으로 분할하면 안 됨 |
| A02 [Multi-Session, Multi-Device Acoustic Dataset for Progressive Tool Degradation Monitoring](https://zenodo.org/records/18971675) | shop-vac 정상/고장, 진공청소기 필터 막힘 단계, 샌더 new/moderate/worn-faulty 등 | 논문 기준 265개 녹음, 약 23.97시간, 48 kHz, 8종 보급형 녹음기기. 배포 압축파일 약 6.53 GB | **데이터 Zenodo 메타데이터는 CC BY 4.0**. 논문 자체의 CC BY-NC-ND와 구분. **최우선**. 모든 하위 작업을 동일한 정상/불량 이진 라벨로 뭉치면 안 됨 |
| A03 [IM-VACD](https://data.mendeley.com/datasets/yc8yhg5xjd/1) | 정상 H-H, 회전자 불평형·정렬 불량·권선·전압·굽힘·회전자봉·베어링 등 상태 | 모터 8대. iPhone 13, Galaxy S6, Galaxy A50. 10초. 음향은 제공자 설명상 42 kHz, CSV 첫 열. 가속도 열과 분리 | CC BY 4.0. **우선 후보**. 상태별 모터가 다르므로 개체 음색을 고장으로 학습할 위험. 원본 시간축·샘플레이트 재검수 필요 |
| A04 [Multi-Sensor Condition-Monitoring Dataset of a Brushed DC Servo Motor](https://data.mendeley.com/datasets/g28trvywnx/7) | 정상, 기초 체결 느슨함, 속도 제어기 조정 불량, 전류 제어 계수 변경. 정/역회전 조건 | 약 1 m 거리의 Android 스마트폰 M4A/AAC. 전류·진동계 WAV·XLS도 제공 | CC BY 4.0. 같은 모터의 조건 비교에 유용. 센서들은 **순차 수집**. 설명의 무부하/하중 서술이 서로 달라 README·metadata.csv 대조 필요. 스마트폰 M4A를 사용할 것 |
| A05 [FSTF: Sound Datasets of a Rolling Element Bearing under Various Operating Conditions](https://data.mendeley.com/datasets/n9y9c7xrz3/1) | 정상, 내륜·외륜·볼 손상, 장기 사용에 따른 느슨함 등 | 스마트폰 VibroTeak 앱, 44.1 kHz. 청진기 연결/청진기 미사용의 두 묶음. 수집 WAV를 MATLAB으로 처리 | CC BY 4.0. **청진기 미사용 묶음이 휴대폰 목표에 더 가까움**. 배포 파일 형식·채널은 원본 검수 필요 |
| A06 [Fault Detection using TinyML — Drill](https://github.com/RashadShubita/Fault-Detection-using-TinyML) | 드릴 정상, 베어링·기어·팬 고장 | 저자 논문: 스마트폰으로 약 10 cm 거리, 48 kHz. 저장소 Machines Records에 H/F1/F2/F3/OFF의 FLAC 5개를 확인 | 저장소 GPL-3.0. 데이터 별도 조건은 추가 확인. 장비·원본 세션이 적어 대규모 일반화 주장에는 부족. FFT 기반 소형 시연 후보 |

A01 다운로드는 공식 페이지의 [Google Drive 배포 폴더](https://drive.google.com/drive/folders/1FxJBwPrZy21SBwPBI5rCoRAEEEnD6r7E?usp=sharing), 코드는 [저자 저장소](https://github.com/yucongzh/SSCC-Fault-Benchmark)에 연결된다. 폴더 내용 전체 다운로드는 미실시다. A02의 작업별 라벨·기기 분할은 [데이터 논문](https://pmc.ncbi.nlm.nih.gov/articles/PMC13264106/)에 제시되어 있다. A06 수집 방식은 [저자 소속기관의 논문 원문](https://fada.birzeit.edu/bitstream/20.500.11889/7675/1/Fault_Detection_in_Rotating_Machinery_Based_on_Sound_Signal_Using_Edge_Machine_Learning.pdf)에서 확인했다.

## 4. 일반 마이크·음향 센서로 실측한 정상/이상 후보

휴대폰과 수집 장치가 다르므로 실제 휴대폰 녹음 전이 시험이 필요하다. CSV/MAT라도 **마이크 파형**이면 WAV로 변환해 활용할 수 있다. 반대로 WAV라도 진동계 신호이면 일반 마이크 소리가 아니다.

| ID / 데이터·원본 링크 | 정상·이상 라벨 / 공정 | 음원·규모 | 조건과 평가 |
|---|---|---|---|
| A07 [Sound database of Industrial Machine for Audio Anomaly Detection](https://zenodo.org/records/12685116) | 산업용 공기압축기의 정상·여러 비정상 상태 | WAV, 배포파일 약 1.1 GB. API 파일 목록상 정상 5개·이상 21개, 총 26개. 이는 고장 종류 수가 아님 | CC BY 4.0(API 확인). 실제 산업환경 녹음. **우선 후보**. 파일을 자른 뒤 무작위 분할하지 않을 것 |
| A08 [KAIST Rotating Machine under Varying Load](https://data.mendeley.com/datasets/ztmf3m7h5x/6) | 정상, 베어링 내륜/외륜, 축정렬 불량, 회전자 불평형, 3가지 하중 | 음향 MAT에 timestamp와 Pa 단위 파형. 진동·온도·전류도 제공 | CC BY 4.0. FFT·주파수 대역 에너지·하중별 관리도 연구에 적합. 음향 파형만으로 휴대폰 모델 학습 가능 |
| A09 [UORED-VAFCLS](https://data.mendeley.com/datasets/y2px5tg92h/3) | 베어링 20개, 각각 healthy/developing/faulty. 내륜·외륜·볼·케이지 유형 | 60개 실측 세트, 각 10초, 42 kHz. 마이크·진동 raw CSV/XLSX/MAT 및 파생 스펙트로그램 | CC BY 4.0. 초기 이상과 심한 고장 비교 가능. 베어링 ID로 분할. 파생 이미지 24,000장을 독립 실험 24,000건으로 세면 안 됨. 표는 확인한 v3 기준 |
| A10 [UOEMD-VAFCVS](https://data.mendeley.com/datasets/msxs4vj48g/2) | 정상 + 7종 모터 고장. 고정속도/가감속, 무부하/부하 | 모터 8대, 각 10초·42 kHz. CSV/MAT의 두 번째 열이 마이크 | CC BY 4.0. 다양한 운전조건. IM-VACD와 같은 계열 실험장비이므로 완전히 독립적인 외부 검증으로 취급하기 전 중복 확인 |
| A11 [Brushless DC Motor sound dataset for PdM](https://data.mendeley.com/datasets/j4yr5fmhv4/1) | 정상, 프로펠러 고장, 베어링 고장 | A2212 BLDC 4대, WAV 43개, 약 10초, 16 kHz | CC BY 4.0. 작고 이해가 쉬워 사전 동작 확인에 적합. 본 실험의 유일한 데이터로는 작음 |
| A12 [Journal Bearing Fault Detection in a Vertical Motor-Pump Testbed](https://data.mendeley.com/datasets/x2hrn4vfrt/1) | 정상 및 저널 베어링 간극에 따른 고장, 고정속도/램프속도 | 음향·진동·온도·유압·축변위·전류·RPM 동기 수집, 설명상 25.6 kHz | CC BY 4.0. 모터-펌프 진단과 운전조건별 분석에 유용. 파일 수·음향 센서 구성은 추가 검수 |
| A13 [ASD3DP](https://github.com/LUDO-Lab-Research/ASD3DP) / [원본 배포](https://zenodo.org/records/21313911) | 정상, 벨트 장력 이상, 익스트루더 문제/무압출, 툴헤드 충돌 | Voron 0.2급 프린터 1대. 4마이크·48 kHz. 41세션, 운전시간 약 28.99시간, 선택 10초 클립 9,067개 | CC BY 4.0(API 확인). 실제 녹음이고 일부 고장은 물리적 절차로 유발. 규칙 기반 후보 구간과 사람이 확인한 충돌 라벨을 구분. 프린터 한 대의 한계 |
| A14 [MSM: Multi-Sensor and MTConnect Milling](https://www.nature.com/articles/s41597-026-07255-7) / [데이터 DOI](https://doi.org/10.34740/kaggle/ds/8392825) | 정상 가공, 공정 이상, 공구 결함을 전문가가 3수준으로 주석 | 실험실·산업현장 CNC. s0.wav/s1.wav/s2.wav, label.csv, 전류·진동·MTConnect, 일부 영상 | CC BY 4.0. **실제 제조공정 후보**. 장비마다 센서 구성이 다르므로 음원이 있는 하위집합과 정상/이상 대응부터 확인 |
| A15 [MIMII original](https://zenodo.org/records/3384388) | 팬·펌프·밸브·슬라이드레일 정상/이상. 오염·누설·불평형·손상 등 | 16 kHz·16 bit·8채널, public v1은 기종별 ID 4개. SNR별 배포 총 약 100.2 GB | CC BY-SA 4.0. 실제 기계음 + 실측 공장 배경음의 혼합. SNR 버전은 독립 녹음으로 세면 안 됨. 가벼운 시작에는 DCASE 재구성본 권장 |
| A16 [MIMII DUE](https://zenodo.org/records/4740355) | 팬·기어박스·펌프·슬라이드레일·밸브 정상/이상. 운전·환경 조건 변화 | 5종, 각 6 section. 배포 약 9.4 GB | CC BY-NC-SA 4.0. DCASE 2021과 일부 중복. **속도·하중·잡음이 달라도 고장을 찾는 실험**에 적합 |
| A17 [MIMII DG](https://zenodo.org/records/6529888) | 팬·기어박스·베어링·슬라이드레일·밸브 정상/이상 | 5종 × 3 section, 배포 약 4.4 GB | CC BY-NC-SA 4.0. DCASE 2022 development의 해당 기계 자료와 동일. 도메인 일반화 후보 |
| A18 [ToyADMOS](https://github.com/YumaKoizumi/ToyADMOS-dataset) | 장난감 자동차·컨베이어·기차의 정상 및 부품 손상 | 정상 약 540시간, 이상 12,000개 초과, 4마이크·48 kHz | 원본 LICENSE.pdf 조건 확인 필요. 실제 소형 기계 녹음. DCASE 2020 일부의 원천 자료. 대형 산업장비의 성능 증거와 구분 |
| A19 [ToyADMOS2](https://zenodo.org/records/4580270) | 장난감 자동차·기차, 정상/고장, 기종·부품·속도·마이크 변화 | 각 하위집합 정상 27,000개 초과·이상 8,000개 초과, 48 kHz. lossless MPEG-4 ALS. 설명상 원본 폴더 149 GB, 배포에는 예제 등도 포함 | LICENSE.pdf 조건 확인 필요. 실제 녹음들을 recipe로 조합. 빠른 시작은 DCASE 재구성본. 원본 전체와 예제 용량을 중복 합산하지 않을 것 |
| A20 [IDMT-ISA-Electric-Engine](https://www.idmt.fraunhofer.de/en/publications/datasets/isa-electric-engine.html) / [다운로드](https://zenodo.org/records/7551261) | good 774, broken 789, heavyload 815. 전압·하중 조작으로 상태 유도 | WAV 총 2,378개, 44.1 kHz·32 bit·mono, 배포 약 1.5 GB | CC BY-NC-ND 4.0, 평가 목적 제공. 소형 입문 실험에 적합. **heavyload를 고장으로 자동 취급하지 않을 것**. 기기 3대와 상태의 혼동도 주의 |
| A21 [IDMT-ISA-Compressed-Air](https://www.idmt.fraunhofer.de/en/publications/datasets/isa-compressed-air.html) / [다운로드](https://zenodo.org/records/7551606) | 압축공기 누설 유형·압력·밸브 개방도. 누설/비누설 이진화 가능 | 공식 설명: 5,592개 30초 mono, 48 kHz·32 bit. 4마이크. 세 압축파일 합 약 22.09 GB(API 확인) | CC BY-NC-ND 4.0, 평가 목적 제공. 가청대역 누설음. 라벨을 단순한 폴더명 대신 개방도·실험 조건과 대조 |

A21의 누설/비누설 이진화 사례는 [실제 분석 논문](https://www.mdpi.com/2673-2688/6/7/136)에 있다. 논문에서 정한 밸브 개방도 기준을 원본의 공식 정상/불량 정답과 혼동하지 않는다.

## 5. DCASE 연도별 공개 묶음: 공정 선택 폭

MIMII/ToyADMOS와 중복되는 자료가 많다. 아래는 별도 독립 데이터 7개를 추가 확보했다는 뜻이 아니라, **실제로 내려받아 시작하기 편한 공식 벤치마크 묶음**이다. 일부 연도는 기존 기계의 새 조건과 새 기계 자료를 포함한다.

| 연도 / 공식 경로 | 대상 | 정상·이상과 사용할 때의 핵심 |
|---|---|---|
| [2020 development](https://zenodo.org/records/3678171) | 팬, 펌프, 밸브, 슬라이드레일, ToyCar, ToyConveyor | 6종, 10초·16 kHz·mono의 표준 입문 후보. train 정상, test 정상+이상 |
| [2021 development](https://zenodo.org/records/4562016) | 팬, 기어박스, 펌프, 슬라이드레일, ToyCar, ToyTrain, 밸브 | 운전·환경 변화(source/target). MIMII DUE·ToyADMOS2 원천과 중복 |
| [2022 development](https://zenodo.org/records/6355122) | 팬, 기어박스, 베어링, 슬라이드레일, ToyCar, ToyTrain, 밸브 | 도메인 일반화. MIMII DG와 겹침 |
| [2023 공식 페이지](https://dcase.community/challenge2023/task-first-shot-unsupervised-anomalous-sound-detection-for-machine-condition-monitoring) | 기존 7종 + 평가용 Vacuum, ToyTank, ToyNscale, ToyDrone, bandsaw, grinder, shaker | development 약 2.2 GB. 새 종류 장비 학습/평가. 평가 세트는 additional train + evaluation audio + 공식 정답 도구가 한 묶음 |
| [2024 공식 페이지](https://dcase.community/challenge2024/task-first-shot-unsupervised-anomalous-sound-detection-for-machine-condition-monitoring) | 기존 7종 + 3DPrinter, AirCompressor, BrushlessMotor, HairDryer, HoveringDrone, RoboticArm, Scanner, ToothBrush, ToyCircuit | [dev](https://zenodo.org/records/10902294) 약 2.2 GB, [추가 train](https://zenodo.org/records/11259435) 약 2.0 GB, [평가](https://zenodo.org/records/11363076) 약 0.4 GB. 3DPrinter·RoboticArm train은 수정판 r2 사용 |
| [2025 공식 페이지](https://dcase.community/challenge2025/task-first-shot-unsupervised-anomalous-sound-detection-for-machine-condition-monitoring) | 기존 7종 + AutoTrash, HomeCamera, ToyPet, ToyRCCar, BandSealer, Polisher, ScrewFeeder, CoffeeGrinder | [dev](https://zenodo.org/records/15097779), [추가 train](https://zenodo.org/records/15392814), [평가](https://zenodo.org/records/15519362). 깨끗한 기계음·잡음 전용 추가 자료가 있는 항목도 있음 |
| [2026 development](https://zenodo.org/records/19336329) / [평가](https://zenodo.org/records/20437238) | dev: ToyCar, ToyCarEmu, fan, gearboxEmu, bearingEmu, sliderEmu, valveEmu. eval: ToyDrone, ToothBrush, SewingMachine, BlowerDustCollector, Sander | 평가 음원은 2채널·6/10/16초. dev의 Emu는 별도 표시된 가공 자료이므로 순수 현장 실측으로 일괄 표기하지 않는다. 실제 수집/가공 경로 검수 후 사용. ToyCar는 r2 수정판 |

2023 이후 평가용 장비의 정답은 **파일명에 바로 붙어 있지 않을 수 있다**. 공식 페이지가 연결하는 evaluator/ground truth를 함께 받아야 한다. 2026은 [공식 evaluator](https://github.com/nttcslab/dcase2026_task2_evaluator)에 정답 디렉터리가 있다. 해당 연도의 자료 조건을 우선하며, 일반적으로 2021 이후 소개문에는 CC BY-NC-SA 4.0이 명시된다. 원본 계열의 이용 조건과 개별 배포문을 대조한다.

**DCASE 정상만 학습하는 공식 비교**와 **정상·고장 둘 다 학습하는 별도 지도학습**은 실험을 구분한다. 공식 test의 이상음을 학습에 넣고 공식 비지도 기준선과 같은 조건이라고 보고하면 안 된다. 다른 연도 자료가 같은 원음을 공유하는지도 확인해야 한다.

## 6. 조건부 후보: 권한·형식·출처 추가 확인

| 후보 / 원본 경로 | 확인한 내용 | 바로 주력으로 쓰지 않은 이유 |
|---|---|---|
| B01 [MAFAULDA](https://www02.smt.ufrj.br/~offshore/mfs/page_01.html) | 정상 49개 포함 총 1,951개, 5초·50 kHz. CSV 8번째 열이 Shure SM81 마이크. 정상·불평형·정렬·베어링 고장. 전체 약 13 GB | 음향 데이터는 분명히 있음. 공식 페이지에서 재이용 라이선스를 확인하지 못함. 원본 전체는 진동도 포함하므로 음향만 추출 |
| B02 [GUET Multi-condition Ball Bearing](https://data.mendeley.com/datasets/j99rf8rsrz/1) | [정상](https://data.mendeley.com/datasets/j99rf8rsrz/1), [내륜](https://data.mendeley.com/datasets/w9d6g35kcy/1), [외륜](https://data.mendeley.com/datasets/g2kzkwnkgw/1), [케이지](https://data.mendeley.com/datasets/jvv7p4wfgv/1), [내·외륜 복합](https://data.mendeley.com/datasets/bbvhrygxjz/1). 3속도×3하중, 3마이크, 각 조건 50분·32,768 Hz. CC BY 4.0 | 원본이 B&K의 .bkc 형식. 공개라는 이유만으로 Python에서 즉시 읽힌다고 볼 수 없음. WAV/수치 변환 경로 확보가 우선 |
| B03 [Dremel-Dataset / Hugging Face](https://huggingface.co/datasets/nikhilr2907/Dremel-Dataset) | 카드 기준 3,091건: 정상 1,881, 이상 1,210. 절단·연마 중 원음 WAV + 가공품 사진 + 시간/공간 라벨. 48 kHz·mono. dent/wave/scuff/partial_scuff | **제품 품질 불량**에 가까워 가치가 큼. 그러나 API/card에서 라이선스 미확인, 수집·주석 근거 추가 확인 필요. 원음 audio.wav와 SAM-Audio로 분리한 파생 음원을 구분 |
| B04 [SUBF v2.0 Bearing Faults Sound Data](https://www.kaggle.com/datasets/sumairaziz/subf-v2-0-dataset-bearing-faults-sound-data) | 베어링 음향 후보, 원본 Kaggle 레코드 존재 | 이번 접속에서 Kaggle 본문·조건을 충분히 읽지 못함. 검색에 나온 수량·클래스는 원본 확인값으로 확정하지 않음. v1 진동 데이터와 구분 |
| B05 [AHU Parabolic Acoustic Mirror Bearing Dataset](https://github.com/Lab-of-AMFD/AHU-Parabolic-Acoustic-Mirror-Bearing-Dataset) | 저자 저장소에 음향 데이터와 Google Drive 배포 링크. 반사경 방식과 일반 직접 마이크 방식 비교 | 특수 반사경 음향은 휴대폰 입력과 다름. 정상 클래스·배포파일·데이터 라이선스를 실제 목록으로 재검수해야 함 |
| B06 [HB-Bearing / IEEE DataPort](https://doi.org/10.21227/f6y0-ef20) | 항만 모터 베어링 음향 후보 | 배포 DOI 경로는 확인했으나 원본 설명은 접근 차단으로 열람하지 못함. 정상 클래스·음원·조건의 최종 검수 전이며 확보 완료로 계산하지 않음 |
| B07 [IDMT-ISA-Metal-Balls](https://www.idmt.fraunhofer.de/en/publications/datasets/isa-metal-balls.html) | 금속구의 3종 코팅/표면 상태, 총 2,832 WAV, 44.1 kHz·mono. CC BY-NC-ND 4.0 | 라벨이 K1/K2/K3 **코팅 종류/상태**다. 정상/불량 대응을 공급자 근거 없이 임의로 만들 수 없음 |

## 7. Hugging Face: 사용 경로와 제외할 함정

| 경로 | 용도·판정 |
|---|---|
| [renumics/dcase23-task2-enriched](https://huggingface.co/datasets/renumics/dcase23-task2-enriched) | DCASE 2023 탐색용. 임베딩·이상점수 등 파생 정보 제공. **새로운 독립 수집 데이터가 아님**. 카드의 CC BY 표기만 보고 원천 DCASE 소개문의 비상업 조건이 사라졌다고 해석하지 않는다 |
| [nikhilr2907/Dremel-Dataset](https://huggingface.co/datasets/nikhilr2907/Dremel-Dataset) | B03. 원음과 제품 불량 주석이 있어 추가 검수 가치가 큼. 라이선스 미확인 |
| [hamezksm/machine_noise_dataset](https://huggingface.co/datasets/hamezksm/machine_noise_dataset) | 카드상 normal/bearing_fault/belt_slip 각 33개, 총 99개. 일부 synth_ 파일이 합성 증강이라고 명시. API license=unknown. 원음 출처·실측 여부가 충분히 문서화되지 않아 주력 제외 |
| [mandipgoswami/AnomalyMachine-50K](https://huggingface.co/datasets/mandipgoswami/AnomalyMachine-50K) | 정상/이상 라벨은 있으나 **전체가 신호처리로 만든 합성 기계음**이라고 명시. 팀의 실측 데이터 조건에 맞지 않아 제외 |

## 8. AI Hub 조사 결과

이번 검색에서 아래와 같은 관련 자료를 확인했다. 이름에 센서·음향·정상이 있더라도 휴대폰 원음 학습용인지 확인해야 한다.

| 공식 데이터 | 제공 내용 | 이번 목적의 판정 |
|---|---|---|
| [기계시설물 고장 예지 센서 (238)](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=238) | 정상/베어링/불평형/축정렬/벨트 등, 제공자 명시 진동·전류 | **원음 후보에서 제외**. 정상/고장 센서 데이터라는 이유로 음원으로 소개하지 않음 |
| [SMT 공정 멀티모달 관련 데이터 (71900)](https://www.aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=115&dataSetSn=71900&topMenu=100) | 이미지·센서·정상/불량. 공개 예시의 noise는 81.82 같은 초별 수치 | **원음 보류**. 소개문의 고감도 마이크 언급만으로 WAV가 있다고 확정 불가. 실제 다운로드 파일 목록 확인 필요 |
| [상수관로 누수 감지 (138)](https://www.aihub.or.kr/aihubdata/data/view.do?dataSetSn=138) | 정상 20,000건 포함 총 50,000건. 옥내/옥외누수·기계전기음·환경음. 공식 제공 설명은 텍스트/CSV | **원음 후보에서 제외/추가 확인**. 일반 마이크 파형과 샘플링 정보가 확보되지 않은 상태. 설치형 누수 센서와 폰 마이크의 차이도 큼 |

따라서 “AI Hub에 관련 데이터가 전혀 없다”는 결론이 아니다. **이번 확인 범위에서 바로 쓸 정상/이상 원음이라는 조건은 해외 원본 데이터가 더 명확했다.**

## 9. 논문만 확인되거나 조건에 맞지 않아 별도로 남긴 자료

- [RimNet 알루미늄 휠림 음향 검사](https://www.nature.com/articles/s41598-026-58225-3): 정상/결함 충격음 930건을 보고하지만, 저자는 산업 기밀로 원본 비공개이며 요청 시 제공이라고 명시. 즉시 다운로드 후보가 아니다.
- [Valmet 드릴 파손 음향](https://www.nature.com/articles/s41598-022-13237-7): 정상/이상 산업 드릴 소리 연구. 데이터는 저자에게 합리적 요청 시 제공이라고 명시. 코드 공개와 음원 공개를 혼동하지 않는다.
- [GPLA-12](https://arxiv.org/abs/2106.10277): 12종 가스 배관 누설 조건 684개 음향 신호. 이번에는 정상 비누설 대조군과 휴대폰용 파형 조건을 확인하지 못했으므로 정상/불량 이진화 후보로 확정하지 않았다.
- [Voiceprint Representation of Motor Bearing Acoustic Signals](https://data.mendeley.com/datasets/gprfs9hybk/1): 소개의 주 산출물은 음원에서 만든 스펙트로그램 이미지다. 원음 공급 여부를 확인하지 않고 휴대폰 입력 학습용으로 채택하지 않는다.
- [새 CNC milling tool-life 공개 데이터](https://www.nature.com/articles/s41597-025-04923-y): 해당 데이터 자체는 진동·전류다. 서론에서 음향 관련 연구를 인용했다고 음원이 포함된 것은 아니다.

## 10. GAN·관리도·푸리에 분석을 연결하는 방법

다음은 데이터 특성으로부터 도출한 **설계 제안**이다. 구현과 검증은 모두 미실시다.

1. **푸리에 분석**: 마이크 파형에서 DC를 제거하고 창을 적용한 FFT/STFT를 계산한다. RMS, 첨도, crest factor, 대역별 에너지, 고조파, log-mel 등을 비교한다. 모터·베어링은 회전속도/하중 조건을 함께 본다.
2. **X-bar/R 관리도**: 음원 원파형의 평균은 정상/고장 모두 0 부근일 수 있다. 원파형 평균 대신 RMS·대역 에너지·모델 이상점수 등의 특징을 감시한다. 동일 속도·하중·기기의 합리적인 소집단을 정하고 정상 기준 구간으로 한계를 정한다. 인접/겹침 창의 자기상관을 검사하며, 한 녹음당 점수 하나라면 I-MR/EWMA도 비교한다. [NIST 관리도 설명](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc311.htm), [부분군 크기 1의 분석 예시](https://itl.nist.gov/div898/handbook/pmc/section6/pmc613.htm).
3. **GAN 판별기**: 일반 GAN의 진짜/생성 구분이 자동으로 정상/고장 정답은 아니다. 정상 log-mel로 GANomaly 계열을 학습해 잠재공간·재구성 차이를 이상점수로 쓰는 실험이 가능하다. 단순 FFT 특징 분류기와 AE 기준선도 함께 비교해야 GAN의 효과를 평가할 수 있다. [GANomaly 원 논문](https://arxiv.org/abs/1805.06725).
4. **증강**: 먼저 원본의 기기·개체·세션 단위로 분할하고 Train에만 crop, 시간 이동, 녹음 이득 변화, 실측 배경소음 혼합 등을 적용한다. Test에는 원음 평가와 별도 견고성 평가를 구분한다. 음정/속도 변경은 고장 관련 주파수를 바꿀 수 있으므로 별도 검증한다. GAN이 만든 음원을 실측 고장 정답으로 제시하지 않는다.
5. **실제 폰 입력 검증**: 기존 데이터로 학습한 뒤 새로운 폰·거리·방향·장소에서 평가해야 한다. 스피커로 데이터셋 소리를 재생해 폰으로 녹음하는 시연은 재생 경로의 동작 확인이며 실제 기계 고장 일반화 검증과 구분한다.

추천 시스템 흐름: **장비/운전조건 선택 또는 정상음 등록 → 휴대폰 5~10초 녹음 → 품질 확인 → 특징·이상점수 → 정상/이상/판단 보류 + 주파수 근거**. 공개 데이터가 여러 공정을 포함한다는 사실만으로, 처음 보는 모든 기계의 정상/불량을 바로 판정하는 능력이 입증되지는 않는다.

특히 **장비 고장 라벨**과 **생산품 불량 라벨**을 구별한다. A01·A03·MIMII 등으로 검증하면 “장비 운전 이상 감지”라는 주장이 맞다. 생산품 양품/불량을 주장하려면 B03 같은 품질 라벨 자료의 근거를 확인하거나 별도 제품 검사 정답이 필요하다.

## 11. 우선 확보·검수 순서

1. A01 SSCC의 metadata·split·작은 원음 샘플 확인: 정상/고장 유형, 폰 채널, 세션 ID, 누수 없는 분할 가능성.
2. A02의 manifest·README 확인: shop-vac 정상/고장 또는 sander 마모 중 **한 작업**을 정하고 기기별 분할 유지.
3. 표준 비교용 DCASE 2020 한 기계 또는 2023 development 확보: 원천 데이터 중복과 공식 평가 조건 확인.
4. 공정·고장 원인 진단이 더 중요하면 A03 모터, A07 압축기, A08 KAIST, A14 CNC의 순서로 확장.
5. B03은 라이선스·수집 근거 확인 후 제품 품질 불량 방향의 후보로 판단.

공통 보고 지표 제안: ROC-AUC, PR-AUC, 이상 재현율, 오탐률, 고정 임계값 F1, 기기/세션별 결과, 휴대폰 추론시간. 수치 목표와 분할은 실제 모델 결과를 보기 전에 별도 계획으로 고정한다. **현재 모든 모델 결과는 미실시**다.
