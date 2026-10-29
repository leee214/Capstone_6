package com.factoryguardian.sound.data

/** 설비 상태. 홈 목록·상세 화면의 상태 표시와 정렬 순서에 쓴다. */
enum class MachineStatus(val label: String, val order: Int) {
    ANOMALY("이상", 0),
    CAUTION("주의", 1),
    NORMAL("정상", 2),
    ENROLLING("등록 중", 3),
    UNCHECKED("미점검", 4),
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
) {
    val isReady: Boolean get() = enrolledClips >= requiredClips
}

/** 점검 1회의 기록. T²와 관리한계(UCL)는 같은 조건의 정상 기준으로 계산한 값이다. */
data class InspectionRecord(
    val id: String,
    val dateLabel: String,
    val conditionName: String,
    val t2: Float,
    val ucl: Float,
    val inspector: String,
    val synced: Boolean,
) {
    val isAnomaly: Boolean get() = t2 > ucl
}

/** 정상 기준 대비 주파수 대역별 에너지 차이(dB). */
data class BandDiff(val band: String, val diffDb: Float, val flagged: Boolean)

/** 원인 분류기(3단계 설비)의 후보와 확신도. */
data class CauseCandidate(val name: String, val probability: Float, val checkItems: List<String>)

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
)

/** 판정 결과 화면에 필요한 모든 값. */
data class InspectionResult(
    val machine: Machine,
    val condition: OperatingCondition,
    val t2: Float,
    val ucl: Float,
    val bands: List<BandDiff>,
    val causes: List<CauseCandidate>,
    val baseChecklist: List<String>,
    val qualityScore: Int,
    val analyzedOnDeviceMs: Int,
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
)

data class UserProfile(val name: String, val company: String, val site: String, val role: String)
