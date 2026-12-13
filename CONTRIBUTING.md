# 기여 방법

팀원과 AI 도구 모두 이 문서와 [팀원·AI 도구 작업 규칙](docs/TEAM_AGENT_GUIDE.md)을 따릅니다.

## 브랜치와 Pull Request

1. `main`은 언제나 빌드되고 시험을 통과하는 상태로 둡니다.
2. 작업은 `main`에서 브랜치를 만들어 합니다.

   | 접두사 | 용도 | 예 |
   |---|---|---|
   | `feature/` | 새 기능 | `feature/app-result-3d` |
   | `fix/` | 버그 수정 | `fix/enroll-ucl` |
   | `exp/` | 실험 코드·결과 | `exp/dcase-embeddings` |
   | `docs/` | 문서만 | `docs/final-report` |

3. 작업이 끝나면 Pull Request를 열고 템플릿의 확인 항목을 채웁니다. CI(앱 단위 시험·APK 빌드, Python 문법 검사)가 통과해야 병합합니다.

## 커밋 메시지

[Conventional Commits](https://www.conventionalcommits.org/ko/) 형식을 씁니다.

```
feat: 설비별 원인 분류기 동기화
fix(android): 새 설비 관리한계 계산 수정
docs: 휴대폰 재녹음 시험 결과
exp: DCASE 사전학습 임베딩 비교
chore: CI 설정
```

## 변경 기록

모든 변경은 [docs/CHANGELOG.md](docs/CHANGELOG.md)에 날짜별로 **무엇을 / 어떻게 / 결과 / 왜** 순서로 남깁니다.
보고서·설계서에는 최종 데이터·방법·결과만 쓰고, 바꾼 과정은 CHANGELOG에만 씁니다.

## 데이터 규칙

- 공개 실측 데이터와 직접 녹음한 소리만 씁니다. 소리를 만들어 학습·평가에 쓰지 않습니다.
- 시험 데이터는 학습과 관리한계 설정에 쓰지 않습니다. 방법을 고르는 규칙은 결과를 보기 전에 정합니다.
- 데이터 파일(`*.zip`, `*.wav`)과 개인 리포트는 올리지 않습니다. 받는 방법은 [docs/DATA.md](docs/DATA.md)에 있습니다.

## 시험

```powershell
cd android
.\gradlew.bat :app:testResnetDebugUnitTest
```

원본 데이터가 필요한 엔진 회귀 시험은 `FG_DATA_SOUND`(기본 `<홈>/fg-data/sound`)에 데이터가 있을 때만 실행됩니다.
