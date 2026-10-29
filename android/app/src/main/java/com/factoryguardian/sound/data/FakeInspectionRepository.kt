package com.factoryguardian.sound.data

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * 화면 개발·시연용 가짜 데이터. 실제 서버·DB 구현이 들어오면 DI 모듈에서 교체한다.
 * 값은 화면 예시이며 실험 결과가 아니다(공기압축기 관리한계 174.2만 실험값 규모를 따른다).
 */
@Singleton
class FakeInspectionRepository @Inject constructor() : InspectionRepository {

    override val user = UserProfile(name = "현장 담당자", company = "OO정밀(주)", site = "1공장", role = "설비 보전팀")

    private fun history(values: List<Float>, ucl: Float, condition: String, unsyncedLast: Int = 0): List<InspectionRecord> {
        val days = listOf("9/02", "9/09", "9/16", "9/23", "9/30", "10/07", "10/14", "10/17", "10/21", "10/24", "10/27", "오늘")
        val offset = days.size - values.size
        return values.mapIndexed { i, v ->
            InspectionRecord(
                id = "R$i",
                dateLabel = days[i + offset],
                conditionName = condition,
                t2 = v,
                ucl = ucl,
                inspector = if (i % 2 == 0) "보전팀 A" else "보전팀 B",
                synced = i < values.size - unsyncedLast,
            )
        }
    }

    private val compressorConditions = listOf(
        OperatingCondition("load", "부하 운전", "토출 압력 7 bar 이상, 운전 5분 경과", 30, 30),
        OperatingCondition("unload", "무부하 운전", "압력 도달 후 무부하 전환 상태", 30, 30),
    )

    private val machines = listOf(
        Machine(
            id = "AC-01", name = "공기압축기 1호기", type = "공기압축기", location = "1공장 A동 · 압축기실",
            model = "1단 왕복동 · 5 HP", ratedSpec = "1,440 rpm · 0~35 kg/cm²", recordingPoint = "흡입 밸브 커버 위 30 cm",
            status = MachineStatus.ANOMALY, stage = ServiceStage.CAUSE_MODEL, lastInspected = "오늘 09:12",
            conditions = compressorConditions,
            history = history(listOf(92f, 101f, 96f, 108f, 99f, 112f, 118f, 109f, 131f, 147f, 158f, 236.4f), 174.2f, "부하 운전", 1),
            causeTypesCollected = 7, causeTypesRequired = 7,
        ),
        Machine(
            id = "FN-12", name = "배기 송풍기 FN-12", type = "원심 송풍기", location = "2공장 · 도장 부스 배기",
            model = "터보형 원심 · 7.5 kW", ratedSpec = "1,780 rpm · 160 m³/min", recordingPoint = "흡입구 보호망 정면 50 cm",
            status = MachineStatus.CAUTION, stage = ServiceStage.BASELINE, lastInspected = "어제 16:40",
            conditions = listOf(
                OperatingCondition("high", "고속", "인버터 60 Hz · 댐퍼 100%", 20, 20),
                OperatingCondition("mid", "중속", "인버터 45 Hz · 댐퍼 70%", 20, 20),
            ),
            history = history(listOf(64f, 70f, 66f, 72f, 75f, 81f, 88f, 94f, 101f, 109f, 117f), 128.5f, "고속"),
            causeTypesCollected = 2, causeTypesRequired = 5,
        ),
        Machine(
            id = "AC-02", name = "공기압축기 2호기", type = "공기압축기", location = "1공장 A동 · 압축기실",
            model = "1단 왕복동 · 5 HP", ratedSpec = "1,440 rpm · 0~35 kg/cm²", recordingPoint = "흡입 밸브 커버 정면 30 cm",
            status = MachineStatus.NORMAL, stage = ServiceStage.CAUSE_MODEL, lastInspected = "오늘 09:25",
            conditions = compressorConditions,
            history = history(listOf(88f, 95f, 91f, 99f, 86f, 104f, 97f, 93f, 101f, 90f, 96f, 92.1f), 168.0f, "부하 운전"),
            causeTypesCollected = 7, causeTypesRequired = 7,
        ),
        Machine(
            id = "GB-07", name = "컨베이어 기어박스 GB-07", type = "기어 감속기", location = "2공장 · 포장 라인",
            model = "헬리컬 2단 · 감속비 1:20", ratedSpec = "입력 1,800 rpm", recordingPoint = "상부 하우징 앞면 20 cm",
            status = MachineStatus.NORMAL, stage = ServiceStage.BASELINE, lastInspected = "10/27 14:05",
            conditions = listOf(OperatingCondition("run", "정상 반송", "라인 정격 속도", 20, 20)),
            history = history(listOf(41f, 45f, 39f, 47f, 44f, 42f, 48f, 43f, 46f, 44f), 71.3f, "정상 반송"),
            causeTypesCollected = 0, causeTypesRequired = 4,
        ),
        Machine(
            id = "FN-14", name = "급기 송풍기 FN-14", type = "원심 송풍기", location = "2공장 · 도장 부스 급기",
            model = "터보형 원심 · 7.5 kW", ratedSpec = "1,780 rpm", recordingPoint = "흡입구 보호망 정면 50 cm",
            status = MachineStatus.ENROLLING, stage = ServiceStage.BASELINE, lastInspected = "등록 진행 중",
            conditions = listOf(
                OperatingCondition("high", "고속", "인버터 60 Hz", 20, 20),
                OperatingCondition("mid", "중속", "인버터 45 Hz", 7, 20),
            ),
            history = emptyList(),
            causeTypesCollected = 0, causeTypesRequired = 4,
        ),
    )

    private val machineFlow = MutableStateFlow(machines.sortedBy { it.status.order })
    private val pendingFlow = MutableStateFlow(
        listOf(
            PendingUpload("U1", "공기압축기 1호기", "점검 녹음 · 판정", "오늘 09:12", "322 KB"),
            PendingUpload("U2", "급기 송풍기 FN-14", "등록 녹음 7건", "오늘 08:40", "2.2 MB"),
            PendingUpload("U3", "배기 송풍기 FN-12", "점검 녹음 · 판정", "어제 16:40", "318 KB"),
        )
    )

    override fun machines(): Flow<List<Machine>> = machineFlow.asStateFlow()
    override fun machine(id: String): Machine? = machines.firstOrNull { it.id == id }
    override fun pendingUploads(): Flow<List<PendingUpload>> = pendingFlow.asStateFlow()

    override fun result(machineId: String): InspectionResult? {
        val m = machine(machineId) ?: return null
        val last = m.history.lastOrNull() ?: return null
        val anomaly = last.isAnomaly
        val bands = if (anomaly) listOf(
            BandDiff("0.2–1 kHz", 1.2f, false), BandDiff("1–2 kHz", 2.3f, false),
            BandDiff("2–4 kHz", 9.7f, true), BandDiff("4–8 kHz", 3.1f, false),
        ) else listOf(
            BandDiff("0.2–1 kHz", 0.4f, false), BandDiff("1–2 kHz", -0.3f, false),
            BandDiff("2–4 kHz", 0.6f, false), BandDiff("4–8 kHz", 0.2f, false),
        )
        val causes = if (anomaly && m.stage == ServiceStage.CAUSE_MODEL) listOf(
            CauseCandidate("흡입 밸브 누설", 0.82f, listOf("흡입 밸브 시트·스프링 마모 확인", "밸브 커버 가스켓 누설 확인")),
            CauseCandidate("토출 밸브 누설", 0.11f, listOf("토출 밸브 시트 이물질 확인")),
            CauseCandidate("피스톤 링 마모", 0.04f, listOf("크랭크실 블로바이 확인")),
        ) else emptyList()
        return InspectionResult(
            machine = m, condition = m.conditions.first(), t2 = last.t2, ucl = last.ucl, bands = bands,
            causes = causes,
            baseChecklist = if (anomaly) listOf("2~4 kHz 대역이 커짐: 누설·마찰음 확인", "흡입 필터 막힘 확인", "볼트 체결·진동 상태 확인")
            else listOf("다음 정기 점검: 11/03"),
            qualityScore = 96, analyzedOnDeviceMs = 184,
        )
    }

    override fun qualityChecks(failed: Boolean): List<QualityCheck> = listOf(
        QualityCheck("녹음 길이", "10.0초", true, "10초를 채워 녹음합니다"),
        QualityCheck("소리 크기", if (failed) "−52 dBFS" else "−21 dBFS", !failed, "녹음 위치 표시에 휴대폰을 더 가까이 둡니다"),
        QualityCheck("소리 찢어짐(클리핑)", "0.0%", true, "케이스에 휴대폰이 닿지 않게 합니다"),
        QualityCheck("끊김·무음 구간", if (failed) "1.8초" else "없음", !failed, "녹음 중 마이크를 손으로 가리지 않습니다"),
        QualityCheck("원본 녹음(UNPROCESSED)", "지원", true, "통화용 소음 제거·자동 음량을 끈 원본 소리입니다"),
    )

    override fun causeOptions(machineId: String): List<String> = listOf(
        "흡입 밸브 누설", "토출 밸브 누설", "역지 밸브 이상", "피스톤 링 마모", "베어링 손상", "플라이휠 이상", "벨트 이상", "기타(직접 입력)",
    )
}
