package com.factoryguardian.sound.data

/** 설비 상태. 홈 목록·상세 화면의 상태 표시와 정렬 순서에 쓴다. */
enum class MachineStatus(val label: String, val order: Int) {
    ANOMALY("이상", 0),
    CAUTION("주의", 1),
    NORMAL("정상", 2),
    UNCHECKED("미점검", 3),
    ENROLLING("등록 중", 4),
}

/** 서비스 제공 단계(설계서 2.2). 1 = 정상 기준만, 3 = 원인 분류기 적용. */
enum class ServiceStage(val label: String) {
    BASELINE("1단계 · 정상 기준"),
    CAUSE_MODEL("3단계 · 원인 분류"),
}

/** 운전 조건. 설비마다 등록된 조건별로 정상 기준(중심, 관리한계)이 따로 있다. */
data class OperatingCondition(
    val id: String,
    val name: String,
    val description: String,
    val enrolledClips: Int,
    val requiredClips: Int,
    val ucl: Double? = null,
) {
    val isReady: Boolean get() = enrolledClips >= requiredClips
}

/** 점검 1회의 기록. T²와 관리한계(UCL)는 같은 조건의 정상 기준으로 계산한 값이다. */
data class InspectionRecord(
    val id: String,
    val createdAt: Long,
    val dateLabel: String,
    val conditionId: String,
    val conditionName: String,
    val t2: Float,
    val ucl: Float,
    val inspector: String,
    val synced: Boolean,
    /** 설정의 '시연용 예시 기록'으로 넣은 값이면 true(실제 판정이 아님). */
    val demo: Boolean = false,
) {
    val isAnomaly: Boolean get() = t2 > ucl
}

/** 정상 기준 대비 주파수 대역별 에너지 차이(dB). */
data class BandDiff(val band: String, val diffDb: Float, val flagged: Boolean)

/** 원인 분류기(3단계 설비)의 후보와 확률(트리 투표 비율). */
data class CauseCandidate(val name: String, val probability: Float, val checkItems: List<String>, val classId: String = "")

data class Machine(
    val id: String,
    val name: String,
    val type: String,
    val location: String,
    val model: String,
    val ratedSpec: String,
    val recordingPoint: String,
    val status: MachineStatus,
    val stage: ServiceStage,
    val lastInspected: String,
    val conditions: List<OperatingCondition>,
    val history: List<InspectionRecord>,
    val causeTypesCollected: Int,
    val causeTypesRequired: Int,
    val baselineId: String? = null,
    val baselineTitle: String? = null,
    val causeModelId: String? = null,
    /** 등록 때 찍은 녹음 위치 사진(없으면 설비 종류별 기본 이미지)과 사진 위 녹음 지점(비율). */
    val spotPhotoPath: String? = null,
    val pinX: Float = 0.5f,
    val pinY: Float = 0.5f,
    val distanceCm: Int = 30,
)

/** 판정 결과 화면에 필요한 모든 값. */
data class InspectionResult(
    val id: String,
    val machine: Machine,
    val condition: OperatingCondition,
    val createdLabel: String,
    val createdAt: Long = 0L,
    val t2: Float,
    val ucl: Float,
    val windowT2: List<Float>,
    val bands: List<BandDiff>,
    val causes: List<CauseCandidate>,
    /** 원인 분류기의 '정상' 확률. 이상 판정인데 이 값이 가장 크면 원인을 단정하지 않는다. */
    val normalProbability: Float?,
    val comparisonTop: String? = null,
    val comparisonGated: String? = null,
    val baseChecklist: List<String>,
    val qualityScore: Int,
    val analyzedOnDeviceMs: Int,
    /** 정상 기준과 이번 녹음의 평균 로그 멜 스펙트럼(0~8 kHz 선형 축, 0~1 정규화). */
    val baselineSpectrum: List<Float>,
    val currentSpectrum: List<Float>,
    val flaggedRange: ClosedFloatingPointRange<Float>?,
    val synced: Boolean,
    val sourceLabel: String,
    val demo: Boolean = false,
) {
    val isAnomaly: Boolean get() = t2 > ucl
}

/** 녹음 품질 검사 항목. 하나라도 실패하면 판정하지 않고 재녹음을 안내한다. */
data class QualityCheck(val name: String, val value: String, val passed: Boolean, val guide: String)

/** 서버로 아직 올리지 못한 항목(오프라인 대기열). */
data class PendingUpload(
    val id: String,
    val machineName: String,
    val kind: String,
    val createdLabel: String,
    val sizeLabel: String,
    val error: String? = null,
)

data class UserProfile(val name: String, val company: String, val site: String, val role: String)
