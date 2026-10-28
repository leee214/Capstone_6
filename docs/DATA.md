# 데이터 출처 · 다운로드 · 검증

데이터 파일은 저장소에 올리지 않는다. 아래 스크립트로 각자 받는다.
기본 저장 위치는 `<홈>/fg-data/sound`이고, 다른 위치를 쓰려면 스크립트에 `--dest`, 코드에는 환경 변수 `FG_DATA_SOUND`를 준다.
받은 파일의 크기·해시는 `data/sound/*-manifest.json`에 기록되어 있다(저장소에 포함).

## 1. 데이터

| 데이터 | 받는 방법 | 파일·크기 | 검증 | 라이선스·조건 |
|---|---|---|---|---|
| **IIT 칸푸르 공기압축기** | `python scripts/download_sound_data.py` | MathWorks 배포 `AirCompressorDataset.zip`, 171,115,842 B | SHA-256 `a6f227bcc8004a46a72830427db5d5bcd26e9eb699a4da41c756bb50a8a17857` | 사용·재배포 허용. 저작권 고지 유지, 아래 논문 인용 필수 |
| **DCASE 2025 Task 2 개발 데이터(팬·기어박스)** | `python scripts/download_dcase2025.py` | Zenodo [10.5281/zenodo.15097779](https://zenodo.org/records/15097779): `dev_fan.zip` 355,989,145 B, `dev_gearbox.zip` 336,590,832 B | MD5 `61b6aae6d5ebb8cb937faa86741fbf47`, `9542948d980fd575426f60f2a41060b8` (스크립트가 Zenodo 값과 자동 대조) | CC BY-NC-SA 4.0, **비상업 연구용** |

받은 뒤 폴더 구조:

```
<홈>/fg-data/sound/
  air-compressor/raw/AirCompressorDataset.zip
  dcase2025-task2/raw/dev_fan.zip
  dcase2025-task2/raw/dev_gearbox.zip
```

코드는 zip을 풀지 않고 바로 읽는다.

### 데이터 내용

| 데이터 | 내용 |
|---|---|
| 공기압축기 | 1단 왕복동 공기압축기 1대. 정상 + 불량 7종(흡입 밸브 누설, 토출 밸브 누설, 역지 밸브, 피스톤 링, 플라이휠, 라이더 벨트, 베어링), 상태당 225개. 16 kHz, 3.125초 WAV. 녹음 세션 정보 없음 → 녹음 번호 구간 분할 사용 |
| DCASE 팬·기어박스 | 기계마다 한 대, 같은 기계를 일부러 손상시켜 이상 소리 녹음. 실제 공장 소음이 섞인 상태로 제공. 기준 조건 정상 990 + 새 조건 정상 10(학습), 조건별 정상 50 + 이상 50(시험, 이상 종류 미표시). 16 kHz, 10초. 팬은 섞인 소음 종류(기준 A·B·C, 새 D·E), 기어박스는 속성 `pro`(기준 A~F, 새 X·Y·Z)가 조건별로 다름 |

### 인용

- N. K. Verma, R. K. Sevakula, S. Dixit, and A. Salour, "Intelligent condition based monitoring using acoustic signals for air compressors," IEEE Trans. Reliability, vol. 65, no. 1, pp. 291–309, 2016.
- T. Nishida et al., "Description and discussion on DCASE 2025 challenge task 2: First-shot unsupervised anomalous sound detection for machine condition monitoring," arXiv:2506.10097, 2025.

## 2. 규칙

- 소리·센서 데이터를 처음부터 만들어 학습·평가에 쓰지 않는다. 임의의 소음을 섞지 않는다.
- 새 데이터를 받으면 다운로드 스크립트와 manifest(크기·해시)를 함께 만들고 `docs/CHANGELOG.md`에 기록한다.
